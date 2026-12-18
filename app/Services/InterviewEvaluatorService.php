<?php

namespace App\Services;

use App\Models\InterviewSession;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;

class InterviewEvaluatorService
{
    /**
     * Role metadata matching dashboard and live session options.
     */
    public const ROLES = [
        'software_engineer' => 'Software Engineer',
        'machine_learning' => 'Machine Learning Engineer',
    ];

    /**
     * Supported test types and nominal durations.
     */
    public const TEST_TYPES = [
        'behavioral' => ['title' => 'Behavioral interview', 'duration' => '30 min'],
        'system_design' => ['title' => 'System design', 'duration' => '45 min'],
        'coding_algorithms' => ['title' => 'Coding & algorithms', 'duration' => '45 min'],
        'ml_system_design' => ['title' => 'ML system design', 'duration' => '45 min'],
        'model_deep_dive' => ['title' => 'Model & math deep-dive', 'duration' => '45 min'],
    ];

    public const SENIORITIES = ['Junior', 'Mid-level', 'Senior'];

    /**
     * Curated question pools keyed by role and test type.
     */
    public function questionBank(): array
    {
        return [
            'software_engineer' => [
                'behavioral' => [
                    ['category' => 'Systems thinking', 'text' => 'Walk me through a time you had to simplify a complex backend workflow under tight engineering constraints.'],
                    ['category' => 'Architecture', 'text' => 'Tell me about a production performance bottleneck you diagnosed and how you measured the improvement.'],
                    ['category' => 'Collaboration', 'text' => 'Describe a technical disagreement you had with a teammate or product manager, and how you resolved it.'],
                    ['category' => 'Problem solving', 'text' => 'Tell me about the most challenging bug you ever tracked down. What was your debugging strategy?'],
                    ['category' => 'Code quality', 'text' => 'How do you balance shipping features quickly with paying down technical debt in a growing codebase?'],
                    ['category' => 'Ownership', 'text' => 'Share an example of a project that went off-track near release and what you did to recover.'],
                ],
                'system_design' => [
                    ['category' => 'API Resilience', 'text' => 'How would you design a rate-limited REST API that handles sudden ten-x traffic spikes gracefully?'],
                    ['category' => 'Caching', 'text' => 'Walk me through your caching strategy for a read-heavy dashboard where data freshness still matters.'],
                    ['category' => 'Async Processing', 'text' => 'How would you design a reliable background job queue for sending notifications without duplicate deliveries?'],
                    ['category' => 'Database Scaling', 'text' => 'When a single relational database starts hitting write bottlenecks, what steps do you evaluate first?'],
                    ['category' => 'Observability', 'text' => 'How would you instrument a distributed checkout service so engineers can pinpoint latency spikes quickly?'],
                ],
                'coding_algorithms' => [
                    ['category' => 'Data Structures', 'text' => 'How would you choose between a hash map, a balanced tree, and a trie when implementing autocomplete search?'],
                    ['category' => 'Complexity', 'text' => 'Explain how you would optimize a slow nested-loop matching algorithm from quadratic time to linearithmic or linear time.'],
                    ['category' => 'Concurrency', 'text' => 'How do you prevent race conditions when two requests try to update the same inventory balance simultaneously?'],
                    ['category' => 'Refactoring', 'text' => 'Walk me through how you would structure unit and edge-case tests for a recursive parser function.'],
                    ['category' => 'Streaming Data', 'text' => 'How would you compute the top-k most frequent search queries over a continuous stream of events?'],
                ],
            ],
            'machine_learning' => [
                'behavioral' => [
                    ['category' => 'Model evaluation', 'text' => 'Tell me about a time your machine learning model performed well offline but struggled in production.'],
                    ['category' => 'Data quality', 'text' => 'Walk me through how you handled a heavily imbalanced or noisy dataset in a past ML project.'],
                    ['category' => 'Collaboration', 'text' => 'Describe how you explained a complex model trade-off, such as precision versus recall, to non-technical stakeholders.'],
                    ['category' => 'Experimentation', 'text' => 'Tell me about an experiment that failed to beat the baseline and what you learned from it.'],
                    ['category' => 'Ownership', 'text' => 'Share an example where data leakage crept into an experiment and how you caught and fixed it.'],
                ],
                'ml_system_design' => [
                    ['category' => 'Inference Latency', 'text' => 'How would you design a real-time inference pipeline that keeps latency low while handling data drift?'],
                    ['category' => 'Feature Store', 'text' => 'How do you ensure training-serving consistency when computing streaming user features?'],
                    ['category' => 'Deployment', 'text' => 'Explain how you would roll out a new recommendation model safely using shadow testing or canary traffic.'],
                    ['category' => 'Monitoring', 'text' => 'What signals would you monitor in production to detect concept drift before business KPIs drop?'],
                    ['category' => 'Feedback Loops', 'text' => 'How do you design an automated retraining pipeline when ground-truth labels arrive days later?'],
                ],
                'model_deep_dive' => [
                    ['category' => 'Optimization', 'text' => 'How do you decide whether to improve your training data, change the model architecture, or tune hyperparameters?'],
                    ['category' => 'Loss Functions', 'text' => 'When would you choose focal loss or weighted cross-entropy over standard cross-entropy, and why?'],
                    ['category' => 'Generalization', 'text' => 'Explain the bias-variance trade-off in practice and which regularization techniques you reach for first.'],
                    ['category' => 'Metrics', 'text' => 'Why can ROC-AUC be misleading on highly imbalanced datasets, and what alternative metric would you pair with it?'],
                    ['category' => 'Compression', 'text' => 'Explain how quantization or distillation helps deploy deep models to resource-constrained environments.'],
                ],
            ],
        ];
    }

    /**
     * Pick randomized questions for the selected role and test type.
     */
    public function pickQuestions(string $role, string $testType, int $count = 5): array
    {
        $bank = $this->questionBank();
        $rolePool = $bank[$role] ?? $bank['software_engineer'];
        $pool = $rolePool[$testType] ?? reset($rolePool);

        $items = $pool;
        shuffle($items);

        return array_slice($items, 0, min($count, count($items)));
    }

    /**
     * Evaluate a candidate's answer using external LLM if configured, else deterministic STAR/clarity analysis.
     */
    public function evaluateAnswer(
        string $role,
        string $seniority,
        string $testType,
        string $category,
        string $question,
        ?string $transcript,
        int $durationSeconds = 0
    ): array {
        $cleanTranscript = trim((string) $transcript);
        $wordCount = $cleanTranscript === '' ? 0 : str_word_count($cleanTranscript);
        $wpm = ($durationSeconds > 5 && $wordCount > 0)
            ? (int) round(($wordCount / $durationSeconds) * 60)
            : null;

        if ($wordCount === 0) {
            return [
                'score' => 0,
                'clarity_score' => 0,
                'star_score' => 0,
                'words_per_minute' => null,
                'feedback' => 'No spoken or typed answer was recorded for this question.',
                'try_next' => 'Ensure your microphone is unmuted or type your key points before moving to the next question.',
                'follow_up_question' => null,
            ];
        }

        // Try Gemini or OpenAI if API key is configured
        $aiResult = $this->tryAiEvaluation($role, $seniority, $testType, $category, $question, $cleanTranscript, $wpm);
        if ($aiResult !== null) {
            return array_merge($aiResult, [
                'words_per_minute' => $wpm,
            ]);
        }

        return $this->heuristicEvaluation($role, $testType, $category, $cleanTranscript, $wordCount, $wpm);
    }

    /**
     * Compute aggregate session score and summary feedback.
     */
    public function summarizeSession(InterviewSession $session): array
    {
        $answers = $session->answers()->get();
        $scored = $answers->filter(fn ($a) => $a->score !== null && $a->score > 0);

        if ($scored->isEmpty()) {
            return [
                'overall_score' => 0,
                'summary_feedback' => 'Session ended without recorded answers. Try another short session with your microphone enabled.',
            ];
        }

        $avgOverall = (int) round($scored->avg('score'));
        $avgClarity = (int) round($scored->avg('clarity_score') ?? $avgOverall);
        $avgStar = (int) round($scored->avg('star_score') ?? $avgOverall);

        $strength = $avgClarity >= $avgStar
            ? 'Clear pacing and verbal delivery'
            : 'Solid STAR storytelling structure';

        $focusArea = $avgStar < 75
            ? 'Quantify your outcomes earlier using concrete numbers or latency/impact metrics.'
            : ($avgClarity < 75
                ? 'Keep answers concise around 60 to 120 words per point with explicit transitions.'
                : 'Practice defending architectural trade-offs under deeper follow-up questions.');

        return [
            'overall_score' => $avgOverall,
            'summary_feedback' => sprintf(
                'Answered %d of %d questions. Strength: %s (Clarity %d%%, Structure %d%%). Next step: %s',
                $scored->count(),
                $session->total_questions,
                $strength,
                $avgClarity,
                $avgStar,
                $focusArea
            ),
        ];
    }

    protected function tryAiEvaluation(
        string $role,
        string $seniority,
        string $testType,
        string $category,
        string $question,
        string $transcript,
        ?int $wpm
    ): ?array {
        $geminiKey = config('services.gemini.key');
        $openaiKey = config('services.openai.key');

        if (empty($geminiKey) && empty($openaiKey)) {
            return null;
        }

        $roleLabel = self::ROLES[$role] ?? $role;
        $prompt = <<<PROMPT
You are Satria, an experienced technical interviewer evaluating a {$seniority} {$roleLabel} candidate on {$testType} ({$category}).
Question: "{$question}"
Candidate transcript (speaking pace: {$wpm} wpm): "{$transcript}"

Respond strictly as JSON with keys:
- "score" (integer 0-100)
- "clarity_score" (integer 0-100)
- "star_score" (integer 0-100)
- "feedback" (concise 1-2 sentence evaluation)
- "try_next" (concise 1 sentence actionable tip)
- "follow_up_question" (1 natural interviewer follow-up question)
PROMPT;

        try {
            if (!empty($geminiKey)) {
                $model = config('services.gemini.model', 'gemini-2.5-flash');
                $response = Http::timeout(12)->post(
                    "https://generativelanguage.googleapis.com/v1beta/models/{$model}:generateContent?key={$geminiKey}",
                    [
                        'contents' => [['parts' => [['text' => $prompt]]]],
                        'generationConfig' => ['responseMimeType' => 'application/json'],
                    ]
                );

                if ($response->successful()) {
                    $rawText = data_get($response->json(), 'candidates.0.content.parts.0.text');
                    $parsed = $this->parseJsonResult($rawText);
                    if ($parsed !== null) {
                        return $parsed;
                    }
                }
            }

            if (!empty($openaiKey)) {
                $response = Http::timeout(12)
                    ->withToken($openaiKey)
                    ->post('https://api.openai.com/v1/chat/completions', [
                        'model' => config('services.openai.model', 'gpt-4o-mini'),
                        'response_format' => ['type' => 'json_object'],
                        'messages' => [
                            ['role' => 'system', 'content' => 'Return valid JSON only.'],
                            ['role' => 'user', 'content' => $prompt],
                        ],
                    ]);

                if ($response->successful()) {
                    $rawText = data_get($response->json(), 'choices.0.message.content');
                    $parsed = $this->parseJsonResult($rawText);
                    if ($parsed !== null) {
                        return $parsed;
                    }
                }
            }
        } catch (\Throwable $e) {
            Log::warning('AI evaluation fallback triggered: ' . $e->getMessage());
        }

        return null;
    }

    protected function parseJsonResult(?string $raw): ?array
    {
        if (empty($raw)) {
            return null;
        }

        $decoded = json_decode($raw, true);
        if (!is_array($decoded) || !isset($decoded['score'], $decoded['feedback'])) {
            return null;
        }

        return [
            'score' => max(0, min(100, (int) $decoded['score'])),
            'clarity_score' => max(0, min(100, (int) ($decoded['clarity_score'] ?? $decoded['score']))),
            'star_score' => max(0, min(100, (int) ($decoded['star_score'] ?? $decoded['score']))),
            'feedback' => (string) $decoded['feedback'],
            'try_next' => (string) ($decoded['try_next'] ?? 'Lead with measurable outcome in your opening sentence.'),
            'follow_up_question' => isset($decoded['follow_up_question']) ? (string) $decoded['follow_up_question'] : null,
        ];
    }

    protected function heuristicEvaluation(
        string $role,
        string $testType,
        string $category,
        string $transcript,
        int $wordCount,
        ?int $wpm
    ): array {
        $lower = strtolower($transcript);

        // 1. Structure & STAR completeness
        $hasContext = (bool) preg_match('/\b(when|while|during|project|team|legacy|problem|issue|challenge|bottleneck)\b/i', $lower);
        $hasAction = (bool) preg_match('/\b(i built|i designed|i refactored|i led|implemented|migrated|optimized|debugged|reduced|introduced|created|used)\b/i', $lower);
        $hasResult = (bool) preg_match('/(\d+%|\d+x|\d+\s*(ms|sec|seconds|minutes|hours|users|requests)|result|outcome|improved|faster|saved|increased|decreased)/i', $lower);
        $hasTradeoff = (bool) preg_match('/\b(trade-off|tradeoff|because|instead of|compared to|however|risk|constraint|latency|throughput|scale)\b/i', $lower);

        $starScore = 45
            + ($hasContext ? 14 : 0)
            + ($hasAction ? 18 : 0)
            + ($hasResult ? 15 : 0)
            + ($hasTradeoff ? 8 : 0);

        // 2. Depth & domain relevance
        $domainTerms = $role === 'machine_learning'
            ? ['model', 'dataset', 'feature', 'drift', 'precision', 'recall', 'auc', 'latency', 'training', 'baseline', 'overfitting', 'validation']
            : ['api', 'database', 'cache', 'redis', 'index', 'query', 'queue', 'latency', 'throughput', 'test', 'service', 'architecture'];

        $matchedDomain = 0;
        foreach ($domainTerms as $term) {
            if (str_contains($lower, $term)) {
                $matchedDomain++;
            }
        }

        $lengthBonus = match (true) {
            $wordCount >= 75 => 32,
            $wordCount >= 40 => 24,
            $wordCount >= 20 => 15,
            default => 6,
        };

        $paceBonus = ($wpm !== null && $wpm >= 105 && $wpm <= 165) ? 10 : 4;
        $clarityScore = min(98, 48 + $lengthBonus + $paceBonus + min(8, $matchedDomain * 3));
        $overallScore = min(98, (int) round(($starScore * 0.52) + ($clarityScore * 0.48)));

        // Build specific feedback
        $strengths = [];
        $improvements = [];

        if ($hasContext && $hasAction) {
            $strengths[] = 'clear context and ownership of technical actions';
        } elseif ($wordCount >= 25) {
            $strengths[] = 'direct explanation of your approach';
        }

        if ($hasResult) {
            $strengths[] = 'concrete measurable outcomes';
        } else {
            $improvements[] = 'Include one specific metric (for example latency drop, error reduction, or time saved).';
        }

        if (!$hasTradeoff) {
            $improvements[] = 'Explicitly explain one trade-off or alternative you considered and why you rejected it.';
        }

        if ($wordCount < 35) {
            $improvements[] = 'Expand your answer with the concrete steps you personally executed.';
        }

        $feedback = !empty($strengths)
            ? 'Good response showing ' . implode(' and ', $strengths) . '.'
            : 'Answer recorded. Adding clearer problem context and measurable impact will make it stronger.';

        $tryNext = $improvements[0] ?? 'Lead with the final user or system outcome in your first 15 seconds.';

        $followUpMap = [
            'behavioral' => 'What pushback or constraint made that decision difficult, and what would you do differently next time?',
            'system_design' => 'If traffic increased another five times or a downstream dependency timed out, what breaks first in your design?',
            'coding_algorithms' => 'What are the worst-case time and space complexities of that approach, and what edge cases would you test first?',
            'ml_system_design' => 'How would you detect silent data drift in production before business metrics degrade?',
            'model_deep_dive' => 'Why was that loss or evaluation metric better suited than standard alternatives for your dataset?',
        ];

        return [
            'score' => $overallScore,
            'clarity_score' => $clarityScore,
            'star_score' => min(98, $starScore),
            'words_per_minute' => $wpm,
            'feedback' => $feedback,
            'try_next' => $tryNext,
            'follow_up_question' => $followUpMap[$testType] ?? "In {$category}, how did you verify that your solution held up in production?",
        ];
    }
}
