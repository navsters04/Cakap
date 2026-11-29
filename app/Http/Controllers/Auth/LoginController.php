<?php

namespace App\Http\Controllers\Auth;

use App\Http\Controllers\Controller;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;

class LoginController extends Controller
{
    public function showLoginForm()
    {
        return view('auth.login');
    }

    public function authenticate(Request $request)
    {
        // TS-01-3: Menolak proses login jika field wajib dikosongkan
        $credentials = $request->validate([
            'login'    => ['required', 'string'],
            'password' => ['required', 'string'],
        ], [
            'login.required'    => 'Username atau Email wajib diisi.',
            'password.required' => 'Password wajib diisi.',
        ]);

        $loginInput = trim($credentials['login']);
        $fieldType  = filter_var($loginInput, FILTER_VALIDATE_EMAIL) ? 'email' : 'username';

        // TS-01-1: Validasi kredensial dan redirect ke dashboard
        if (Auth::attempt([$fieldType => strtolower($loginInput), 'password' => $credentials['password']], $request->boolean('remember'))) {
            $request->session()->regenerate();

            return redirect()->intended('/dashboard');
        }

        // TS-01-2: Memunculkan pesan error kredensial tidak valid
        return back()->withErrors([
            'login' => 'Kredensial tidak valid. Username/Email atau password salah.',
        ])->onlyInput('login');
    }

    public function logout(Request $request)
    {
        $user = $request->user();

        // Bug #4: Cabut semua token API (jika memakai Sanctum/token) agar token lama tidak bisa dipakai ulang
        if ($user && method_exists($user, 'tokens')) {
            $user->tokens()->delete();
        }

        Auth::logout();

        // Hancurkan session aktif & buat CSRF token baru
        $request->session()->invalidate();
        $request->session()->regenerateToken();

        return redirect()->route('login')->with('status', 'Kamu berhasil logout.');
    }
}
