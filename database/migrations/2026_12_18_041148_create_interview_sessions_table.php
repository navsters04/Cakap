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
        Schema::create('interview_sessions', function (Blueprint $table) {
            $table->id();
            $table->foreignId('user_id')->constrained()->cascadeOnDelete();
            $table->string('role', 60);
            $table->string('seniority', 30);
            $table->string('test_type', 60);
            $table->string('status', 30)->default('in_progress');
            $table->unsignedInteger('total_questions')->default(5);
            $table->unsignedInteger('duration_seconds')->default(0);
            $table->unsignedTinyInteger('overall_score')->nullable();
            $table->text('summary_feedback')->nullable();
            $table->timestamp('started_at')->nullable();
            $table->timestamp('completed_at')->nullable();
            $table->timestamps();
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('interview_sessions');
    }
};
