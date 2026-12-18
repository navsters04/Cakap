<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     */
    public function up(): void
    {
        Schema::create('interview_answers', function (Blueprint $table) {
            $table->id();
            $table->foreignId('interview_session_id')->constrained()->cascadeOnDelete();
            $table->unsignedTinyInteger('question_order');
            $table->string('question_category', 80);
            $table->text('question_text');
            $table->text('transcript')->nullable();
            $table->text('follow_up_question')->nullable();
            $table->text('follow_up_transcript')->nullable();
            $table->unsignedTinyInteger('score')->nullable();
            $table->unsignedTinyInteger('clarity_score')->nullable();
            $table->unsignedTinyInteger('star_score')->nullable();
            $table->text('feedback')->nullable();
            $table->text('try_next')->nullable();
            $table->unsignedInteger('duration_seconds')->default(0);
            $table->unsignedInteger('words_per_minute')->nullable();
            $table->timestamps();

            $table->unique(['interview_session_id', 'question_order']);
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('interview_answers');
    }
};
