<?php

use App\Http\Controllers\Auth\LoginController;
use App\Http\Controllers\Auth\RegisterController;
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
        // Ubah ke 'dashboard' jika file sudah dipindah ke resources/views/dashboard.blade.php
        return view('auth.dashboard', compact('users'));
    })->name('dashboard');

    Route::post('/logout', [LoginController::class, 'logout'])->name('logout');
});

// Bug #3: Tangkap semua URL acak/tidak valid (contoh: /aaaaaa) dan kembalikan 404
Route::fallback(function () {
    abort(404);
});
