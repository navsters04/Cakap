<?php

namespace Tests\Feature;

use App\Models\InterviewSession;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class InterviewSessionTest extends TestCase
{
    use RefreshDatabase;

    private function createUser(string $username = 'fadhil', string $email = 'fadhil@example.com'): User
    {
        return User::create([
            'first_name' => ucfirst($username),
            'last_name' => 'Prathama',
            'username' => $username,
            'email' => $email,
            'password' => 'password123',
        ]);
    }

    public function test_guest_is_redirected_to_login_when_accessing_interview_start(): void
    {
        $response = $this->get('/interview/start?role=software_engineer&seniority=Senior&test_type=behavioral');

        $response->assertRedirect(route('login'));
    }

    public function test_authenticated_user_can_start_interview_session_and_not_hit_fallback_404(): void
    {
        $user = $this->createUser();

        $response = $this->actingAs($user)->get('/interview/start?role=machine_learning&seniority=Mid-level&test_type=ml_system_design');

        $response->assertStatus(200);
        $response->assertViewIs('interview.live');
        $response->assertViewHas('session');
        $response->assertViewHas('questions');
        $response->assertSee('btn-prev-q', false);
        $response->assertSee('btn-next-q', false);
        $response->assertSee('btn-auto-next', false);
        $response->assertSee('goToQuestion', false);

        $this->assertDatabaseHas('interview_sessions', [
            'user_id' => $user->id,
            'role' => 'machine_learning',
            'seniority' => 'Mid-level',
            'test_type' => 'ml_system_design',
            'status' => 'in_progress',
            'total_questions' => 5,
        ]);
    }

    public function test_user_can_store_and_evaluate_answer_and_finish_session(): void
    {
        $user = $this->createUser();
        $session = InterviewSession::create([
            'user_id' => $user->id,
            'role' => 'software_engineer',
            'seniority' => 'Senior',
            'test_type' => 'system_design',
            'status' => 'in_progress',
            'total_questions' => 5,
            'started_at' => now(),
        ]);

        $answerResponse = $this->actingAs($user)->postJson(route('interview.answers.store', $session), [
            'question_order' => 1,
            'question_category' => 'API Resilience',
            'question_text' => 'How would you design a rate-limited REST API that handles sudden traffic spikes?',
            'transcript' => 'During a previous project when traffic spiked 10x, I designed a Redis token-bucket rate limiter instead of hitting the database directly because of latency constraints. As a result, p95 latency dropped 40% and error rate stayed near zero.',
            'duration_seconds' => 30,
        ]);

        $answerResponse->assertStatus(200)
            ->assertJsonPath('ok', true)
            ->assertJsonStructure([
                'ok',
                'answer' => ['id', 'interview_session_id', 'question_order', 'score', 'clarity_score', 'star_score', 'feedback', 'try_next', 'follow_up_question'],
                'evaluation' => ['score', 'clarity_score', 'star_score', 'feedback', 'try_next', 'follow_up_question'],
            ]);

        $this->assertDatabaseHas('interview_answers', [
            'interview_session_id' => $session->id,
            'question_order' => 1,
            'question_category' => 'API Resilience',
        ]);

        $finishResponse = $this->actingAs($user)->postJson(route('interview.finish', $session), [
            'duration_seconds' => 125,
        ]);

        $finishResponse->assertStatus(200)
            ->assertJsonPath('ok', true)
            ->assertJsonPath('redirect_url', route('dashboard'));

        $session->refresh();
        $this->assertSame('completed', $session->status);
        $this->assertSame(125, $session->duration_seconds);
        $this->assertGreaterThan(0, $session->overall_score);
        $this->assertNotNull($session->completed_at);
        $this->assertNotEmpty($session->summary_feedback);
    }

    public function test_other_user_cannot_modify_another_users_interview_session(): void
    {
        $owner = $this->createUser('owner', 'owner@example.com');
        $other = $this->createUser('intruder', 'intruder@example.com');

        $session = InterviewSession::create([
            'user_id' => $owner->id,
            'role' => 'software_engineer',
            'seniority' => 'Senior',
            'test_type' => 'behavioral',
            'status' => 'in_progress',
            'total_questions' => 5,
            'started_at' => now(),
        ]);

        $this->actingAs($other)
            ->postJson(route('interview.answers.store', $session), [
                'question_order' => 1,
                'question_category' => 'Ownership',
                'question_text' => 'Test question',
                'transcript' => 'Test transcript',
                'duration_seconds' => 10,
            ])
            ->assertStatus(403);

        $this->actingAs($other)
            ->postJson(route('interview.finish', $session))
            ->assertStatus(403);
    }

    public function test_unknown_routes_still_return_404(): void
    {
        $this->get('/non-existent-random-page')->assertStatus(404);
    }
}
