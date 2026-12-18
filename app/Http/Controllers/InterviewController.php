<?php

namespace App\Http\Controllers;

use App\Models\InterviewSession;
use App\Services\InterviewEvaluatorService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class InterviewController extends Controller
{
    public function __construct(
        protected InterviewEvaluatorService $evaluator
    ) {}

    /**
     * Create a new interview session and render the Live Session studio.
     */
    public function start(Request $request)
    {
        $role = $request->query('role', 'software_engineer');
        if (!array_key_exists($role, InterviewEvaluatorService::ROLES)) {
            $role = 'software_engineer';
        }

        $seniority = $request->query('seniority', 'Senior');
        if (!in_array($seniority, InterviewEvaluatorService::SENIORITIES, true)) {
            $seniority = 'Senior';
        }

        $testType = $request->query('test_type', 'behavioral');
        if (!array_key_exists($testType, InterviewEvaluatorService::TEST_TYPES)) {
            $testType = 'behavioral';
        }

        $questions = $this->evaluator->pickQuestions($role, $testType, 5);

        $session = InterviewSession::create([
            'user_id' => $request->user()->id,
            'role' => $role,
            'seniority' => $seniority,
            'test_type' => $testType,
            'status' => 'in_progress',
            'total_questions' => count($questions),
            'duration_seconds' => 0,
            'started_at' => now(),
        ]);

        return view('interview.live', [
            'session' => $session,
            'questions' => $questions,
            'roleKey' => $role,
            'seniority' => $seniority,
            'testType' => $testType,
        ]);
    }

    /**
     * Save and evaluate a candidate's answer for a question in the active session.
     */
    public function storeAnswer(Request $request, InterviewSession $session): JsonResponse
    {
        abort_if($session->user_id !== $request->user()->id, 403);

        $validated = $request->validate([
            'question_order' => ['required', 'integer', 'min:1', 'max:20'],
            'question_category' => ['required', 'string', 'max:80'],
            'question_text' => ['required', 'string', 'max:1000'],
            'transcript' => ['nullable', 'string', 'max:10000'],
            'follow_up_question' => ['nullable', 'string', 'max:1000'],
            'follow_up_transcript' => ['nullable', 'string', 'max:10000'],
            'duration_seconds' => ['nullable', 'integer', 'min:0', 'max:7200'],
        ]);

        $durationSeconds = (int) ($validated['duration_seconds'] ?? 0);

        $evaluation = $this->evaluator->evaluateAnswer(
            $session->role,
            $session->seniority,
            $session->test_type,
            $validated['question_category'],
            $validated['question_text'],
            $validated['transcript'] ?? '',
            $durationSeconds
        );

        $answer = $session->answers()->updateOrCreate(
            ['question_order' => $validated['question_order']],
            [
                'question_category' => $validated['question_category'],
                'question_text' => $validated['question_text'],
                'transcript' => $validated['transcript'] ?? null,
                'follow_up_question' => $validated['follow_up_question'] ?? $evaluation['follow_up_question'],
                'follow_up_transcript' => $validated['follow_up_transcript'] ?? null,
                'score' => $evaluation['score'],
                'clarity_score' => $evaluation['clarity_score'],
                'star_score' => $evaluation['star_score'],
                'feedback' => $evaluation['feedback'],
                'try_next' => $evaluation['try_next'],
                'duration_seconds' => $durationSeconds,
                'words_per_minute' => $evaluation['words_per_minute'],
            ]
        );

        return response()->json([
            'ok' => true,
            'answer' => $answer,
            'evaluation' => $evaluation,
        ]);
    }

    /**
     * Finalize the interview session, compute overall score, and return redirect target.
     */
    public function finish(Request $request, InterviewSession $session): JsonResponse
    {
        abort_if($session->user_id !== $request->user()->id, 403);

        $validated = $request->validate([
            'duration_seconds' => ['nullable', 'integer', 'min:0', 'max:14400'],
        ]);

        $summary = $this->evaluator->summarizeSession($session);

        $session->update([
            'status' => 'completed',
            'duration_seconds' => (int) ($validated['duration_seconds'] ?? $session->duration_seconds),
            'overall_score' => $summary['overall_score'],
            'summary_feedback' => $summary['summary_feedback'],
            'completed_at' => now(),
        ]);

        $request->session()->flash(
            'status',
            sprintf(
                'Sesi selesai! Skor keseluruhan: %d/100. %s',
                $summary['overall_score'],
                $summary['summary_feedback']
            )
        );

        return response()->json([
            'ok' => true,
            'session' => $session->fresh('answers'),
            'redirect_url' => route('dashboard'),
        ]);
    }
}
