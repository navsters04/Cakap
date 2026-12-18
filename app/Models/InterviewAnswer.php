<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class InterviewAnswer extends Model
{
    protected $fillable = [
        'interview_session_id',
        'question_order',
        'question_category',
        'question_text',
        'transcript',
        'follow_up_question',
        'follow_up_transcript',
        'score',
        'clarity_score',
        'star_score',
        'feedback',
        'try_next',
        'duration_seconds',
        'words_per_minute',
    ];

    protected function casts(): array
    {
        return [
            'question_order' => 'integer',
            'score' => 'integer',
            'clarity_score' => 'integer',
            'star_score' => 'integer',
            'duration_seconds' => 'integer',
            'words_per_minute' => 'integer',
        ];
    }

    /**
     * Parent interview session.
     */
    public function session(): BelongsTo
    {
        return $this->belongsTo(InterviewSession::class, 'interview_session_id');
    }
}
