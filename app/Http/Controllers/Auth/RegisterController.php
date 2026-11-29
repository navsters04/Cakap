<?php

namespace App\Http\Controllers\Auth;

use App\Http\Controllers\Controller;
use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Hash;

class RegisterController extends Controller
{
    /**
     * Menampilkan halaman form Sign Up / Register.
     */
    public function showRegistrationForm()
    {
        return view('auth.register');
    }

    /**
     * Memproses pendaftaran akun baru dari form Sign Up (3 input: username, email, password).
     */
    public function store(Request $request)
    {
        $validated = $request->validate([
            'username' => ['required', 'string', 'min:3', 'max:30', 'alpha', 'unique:users,username'],
            'email'    => ['required', 'string', 'email', 'max:255', 'unique:users,email'],
            'password' => ['required', 'string', 'min:8'],
        ], [
            'username.required' => 'Username wajib diisi.',
            'username.min'      => 'Username minimal 3 karakter.',
            'username.max'      => 'Username maksimal 30 karakter.',
            'username.alpha'    => 'Username hanya boleh berisi huruf alfabet (tanpa angka atau simbol).',
            'username.unique'   => 'Username sudah digunakan, silakan pilih yang lain.',
            'email.required'    => 'Email wajib diisi.',
            'email.email'       => 'Format alamat email tidak valid.',
            'email.unique'      => 'Email sudah terdaftar.',
            'password.required' => 'Password wajib diisi.',
            'password.min'      => 'Password minimal 8 karakter.',
        ]);

        $username = strtolower(trim($validated['username']));

        $user = User::create([
            'first_name' => ucfirst($username),
            'last_name'  => '',
            'username'   => $username,
            'email'      => strtolower(trim($validated['email'])),
            'password'   => Hash::make($validated['password']),
        ]);

        Auth::login($user);
        $request->session()->regenerate();

        return redirect()
            ->route('dashboard')
            ->with('status', 'Akun berhasil dibuat! Selamat datang di CAKAP!');
    }
}