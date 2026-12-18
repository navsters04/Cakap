<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;

class InterviewSession extends Model
{
    protected $fillable = [
        'user_id',
        'role',
        'seniority',
        'test_type',
        'status',
        'total_questions',
        'duration_seconds',
        'overall_score',
        'summary_feedback',
        'started_at',
        'completed_at',
    ];

    protected function casts(): array
    {
        return [
            'total_questions' => 'integer',
            'duration_seconds' => 'integer',
            'overall_score' => 'integer',
            'started_at' => 'datetime',
            'completed_at' => 'datetime',
        ];
    }

    /**
     * Owner of this practice session.
     */
    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    /**
     * Ordered answers recorded in this session.
     */
    public function answers(): HasMany
    {
        return $this->hasMany(InterviewAnswer::class)->orderBy('question_order');
    }
}
