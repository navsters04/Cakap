<?php

use App\Http\Controllers\Auth\LoginController;
use App\Http\Controllers\Auth\RegisterController;
use App\Http\Controllers\InterviewController;
use App\Http\Middleware\PreventBackHistory;
use App\Models\User;
use Illuminate\Support\Facades\Route;

// Halaman Publik
Route::get('/', function () {
    return view('home');
})->name('home');

// Rute khusus Guest (belum login)
Route::middleware('guest')->group(function () {
    Route::get('/register', [RegisterController::class, 'showRegistrationForm'])->name('register');
    Route::post('/register', [RegisterController::class, 'store'])->name('register.store');

    Route::get('/login', [LoginController::class, 'showLoginForm'])->name('login');
    Route::post('/login', [LoginController::class, 'authenticate'])->name('login.authenticate');
});

// Rute terproteksi (wajib login + anti-cache setelah logout)
Route::middleware(['auth', PreventBackHistory::class])->group(function () {
    Route::get('/dashboard', function () {
        $users = User::latest()->get();
        return view('auth.dashboard', compact('users'));
    })->name('dashboard');

    Route::get('/interview/start', [InterviewController::class, 'start'])->name('interview.live');
    Route::post('/interview/sessions/{session}/answers', [InterviewController::class, 'storeAnswer'])->name('interview.answers.store');
    Route::post('/interview/sessions/{session}/finish', [InterviewController::class, 'finish'])->name('interview.finish');

    Route::post('/logout', [LoginController::class, 'logout'])->name('logout');
});

// Tangkap semua URL tidak valid dan kembalikan 404 (wajib di paling bawah)
Route::fallback(function () {
    abort(404);
});
