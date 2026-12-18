<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Sign Up - CAKAP! AI Interview Simulation">
    <title>Sign Up | CAKAP!</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="{{ asset('css/globals.css') }}">
    <link rel="stylesheet" href="{{ asset('css/styleguide.css') }}">
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        tailwind.config = {
            corePlugins: { preflight: false },
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Poppins', 'sans-serif']
                    }
                }
            }
        };
    </script>
    <style>
        *, *::before, *::after, html, body, input, button {
            box-sizing: border-box;
            font-family: 'Poppins', sans-serif !important;
        }
    </style>
</head>
<body class="bg-white m-0 p-0 text-[#061E3E] antialiased lg:h-screen lg:overflow-hidden">

    <main class="min-h-screen lg:h-screen w-full grid grid-cols-1 lg:grid-cols-2">

        <!-- ================= KOLOM KIRI: FORM SIGN UP ================= -->
        <section class="flex flex-col justify-between items-center px-6 sm:px-10 lg:px-14 py-4 sm:py-5 lg:h-screen bg-white">
            
            <div class="w-full max-w-[400px] my-auto flex flex-col items-center">
                
                <!-- Brand Logo Cakap -->
                <a href="{{ url('/') }}" class="inline-flex items-center justify-center no-underline mb-2.5 group">
                    <img 
                        src="{{ asset('img/logo.png') }}" 
                        alt="Cakap Logo" 
                        class="h-8 sm:h-9 w-auto object-contain transition-transform duration-200 group-hover:scale-105"
                    >
                </a>

                <!-- Judul & Subjudul -->
                <div class="text-center mb-3.5">
                    <h1 class="text-2xl sm:text-[26px] font-bold text-[#0F172A] m-0 tracking-tight leading-tight">
                        Let's Get You Ready
                    </h1>
                    <p class="text-[11px] text-slate-400 mt-0.5 mb-0">
                        Sign up to start practicing real-world interview questions with AI
                    </p>
                </div>

                <!-- Segmented Tab Switcher: Sign In / Sign Up -->
                <div class="w-full bg-[#EFEFEF] p-1 rounded-2xl grid grid-cols-2 mb-3.5">
                    <a href="{{ route('login') }}" class="py-2 text-center rounded-xl text-[#0F172A] hover:text-[#1264D6] text-xs sm:text-sm font-semibold no-underline transition-colors">
                        Sign In
                    </a>
                    <span class="py-2 text-center rounded-xl bg-[#1264D6] text-white text-xs sm:text-sm font-semibold shadow-sm select-none">
                        Sign Up
                    </span>
                </div>

                <!-- Pesan Error Validasi -->
                @if ($errors->any())
                    <div class="w-full mb-2.5 px-3.5 py-2 rounded-xl bg-red-50 border border-red-200 text-red-600 text-[11px] font-medium">
                        <p class="m-0">{{ $errors->first() }}</p>
                    </div>
                @endif

                <!-- Form Register -->
                <form action="{{ route('register.store') }}" method="POST" class="w-full space-y-2.5">
                    @csrf

                    <!-- Input 1: Username (Sesuai Detail Gambar) -->
                    <div class="relative flex items-center w-full rounded-2xl border-[1.5px] {{ $errors->has('username') ? 'border-red-400 shadow-[0_3px_10px_rgba(239,68,68,0.12)]' : 'border-[#2B7DE9] focus-within:border-[#1264D6] shadow-[0_3px_10px_rgba(43,125,233,0.12)]' }} bg-white px-4 py-2 transition-all">
                        <div class="text-[#0F172A] flex items-center justify-center shrink-0">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/>
                            </svg>
                        </div>

                        <div class="h-7 w-[1.5px] bg-slate-300 mx-3.5 shrink-0"></div>

                        <div class="flex-1 flex flex-col min-w-0">
                            <label for="username" class="text-[10px] font-medium text-slate-400 leading-tight mb-0.5">
                                Username
                            </label>
                            <input
                                id="username"
                                name="username"
                                type="text"
                                value="{{ old('username') }}"
                                placeholder="fadhil"
                                required
                                autocomplete="username"
                                oninput="this.value = this.value.replace(/[^a-zA-Z]/g, ''); checkRegUsername(this);"
                                class="w-full border-0 p-0 text-xs sm:text-[14px] font-medium text-[#0F172A] placeholder-slate-300 focus:outline-none bg-transparent truncate"
                            >
                        </div>

                        <div id="reg-username-valid" class="{{ old('username') ? 'flex' : 'hidden' }} items-center justify-center pl-2 shrink-0">
                            <span class="w-5 h-5 rounded-full bg-[#00A300] text-white flex items-center justify-center">
                                <svg class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/>
                                </svg>
                            </span>
                        </div>
                    </div>

                    <!-- Input 2: Email Address (Sesuai Detail Gambar) -->
                    <div class="relative flex items-center w-full rounded-2xl border-[1.5px] {{ $errors->has('email') ? 'border-red-400 shadow-[0_3px_10px_rgba(239,68,68,0.12)]' : 'border-[#2B7DE9] focus-within:border-[#1264D6] shadow-[0_3px_10px_rgba(43,125,233,0.12)]' }} bg-white px-4 py-2 transition-all">
                        <div class="text-[#0F172A] flex items-center justify-center shrink-0">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25 2.25 0 01-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0019.5 4.5h-15a2.25 2.25 0 00-2.25 2.25m19.5 0v.243a2.25 2.25 0 01-1.07 1.916l-7.5 4.615a2.25 2.25 0 01-2.36 0L3.32 8.91a2.25 2.25 0 01-1.07-1.916V6.75"/>
                            </svg>
                        </div>

                        <div class="h-7 w-[1.5px] bg-slate-300 mx-3.5 shrink-0"></div>

                        <div class="flex-1 flex flex-col min-w-0">
                            <label for="email" class="text-[10px] font-medium text-slate-400 leading-tight mb-0.5">
                                Email Address
                            </label>
                            <input
                                id="email"
                                name="email"
                                type="email"
                                value="{{ old('email') }}"
                                placeholder="name@gmail.com"
                                required
                                autocomplete="email"
                                oninput="checkRegEmail(this)"
                                class="w-full border-0 p-0 text-xs sm:text-[14px] font-medium text-[#0F172A] placeholder-slate-300 focus:outline-none bg-transparent truncate"
                            >
                        </div>

                        <div id="reg-email-valid" class="{{ old('email') ? 'flex' : 'hidden' }} items-center justify-center pl-2 shrink-0">
                            <span class="w-5 h-5 rounded-full bg-[#00A300] text-white flex items-center justify-center">
                                <svg class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/>
                                </svg>
                            </span>
                        </div>
                    </div>

                    <!-- Input 3: Password (Sesuai Detail Gambar) -->
                    <div class="relative flex items-center w-full rounded-2xl border-[1.5px] {{ $errors->has('password') ? 'border-red-400 shadow-[0_3px_10px_rgba(239,68,68,0.12)]' : 'border-[#2B7DE9] focus-within:border-[#1264D6] shadow-[0_3px_10px_rgba(43,125,233,0.12)]' }} bg-white px-4 py-2 transition-all">
                        <div class="text-[#0F172A] flex items-center justify-center shrink-0">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 002.25-2.25v-6.75a2.25 2.25 0 00-2.25-2.25H6.75a2.25 2.25 0 00-2.25 2.25v6.75a2.25 2.25 0 002.25 2.25z"/>
                            </svg>
                        </div>

                        <div class="h-7 w-[1.5px] bg-slate-300 mx-3.5 shrink-0"></div>

                        <div class="flex-1 flex flex-col min-w-0">
                            <label for="password" class="text-[10px] font-medium text-slate-400 leading-tight mb-0.5">
                                Password
                            </label>
                            <input
                                id="password"
                                name="password"
                                type="password"
                                placeholder="••••••••••••••••••••"
                                required
                                autocomplete="new-password"
                                class="w-full border-0 p-0 text-xs sm:text-[14px] font-medium text-[#0F172A] placeholder-slate-300 focus:outline-none bg-transparent tracking-wider"
                            >
                        </div>

                        <button
                            type="button"
                            onclick="toggleRegisterPassword()"
                            aria-label="Toggle Password Visibility"
                            class="pl-2 text-[#0F172A] hover:text-[#1264D6] bg-transparent border-0 cursor-pointer flex items-center justify-center shrink-0"
                        >
                            <svg id="reg-eye-off" class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88"/>
                            </svg>
                            <svg id="reg-eye-on" class="w-5 h-5 hidden" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 010-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178z"/>
                                <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/>
                            </svg>
                        </button>
                    </div>

                    <!-- Tombol Submit: Continue -->
                    <button
                        type="submit"
                        class="w-full py-2.5 sm:py-3 rounded-2xl bg-[#1264D6] hover:bg-[#0B4FB0] active:scale-[0.99] text-white text-xs sm:text-sm font-semibold shadow-[0_6px_16px_rgba(18,100,214,0.28)] border-0 cursor-pointer transition-all"
                    >
                        Continue
                    </button>
                </form>

                <!-- Divider: Or Continue With -->
                <div class="w-full flex items-center gap-3 my-3.5">
                    <div class="flex-1 h-[1px] bg-slate-200"></div>
                    <span class="text-[10px] font-medium text-slate-400">Or Continue With</span>
                    <div class="flex-1 h-[1px] bg-slate-200"></div>
                </div>

                <!-- Social Login Buttons -->
                <div class="flex items-center justify-center gap-3.5">
                    <button type="button" title="Continue with Google" class="w-9 h-9 rounded-full bg-white border border-slate-200 hover:border-slate-300 shadow-sm flex items-center justify-center cursor-pointer transition-transform hover:scale-105">
                        <svg class="w-4 h-4" viewBox="0 0 24 24">
                            <path fill="#4285F4" d="M23.745 12.27c0-.79-.07-1.54-.19-2.27h-11.3v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/>
                            <path fill="#34A853" d="M12.255 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96h-3.98v3.09C3.515 21.3 7.565 24 12.255 24z"/>
                            <path fill="#FBBC05" d="M5.525 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62h-3.98a11.86 11.86 0 000 10.76l3.98-3.09z"/>
                            <path fill="#EA4335" d="M12.255 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C18.205 1.19 15.495 0 12.255 0c-4.69 0-8.74 2.7-10.71 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"/>
                        </svg>
                    </button>

                    <button type="button" title="Continue with Apple" class="w-9 h-9 rounded-full bg-black hover:bg-neutral-800 text-white border-0 shadow-sm flex items-center justify-center cursor-pointer transition-transform hover:scale-105">
                        <svg class="w-4 h-4 fill-current" viewBox="0 0 24 24">
                            <path d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09l.01-.01zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"/>
                        </svg>
                    </button>

                    <button type="button" title="Continue with Facebook" class="w-9 h-9 rounded-full bg-[#1877F2] hover:bg-[#166FE5] text-white border-0 shadow-sm flex items-center justify-center cursor-pointer transition-transform hover:scale-105">
                        <svg class="w-4 h-4 fill-current" viewBox="0 0 24 24">
                            <path d="M13.5 22v-8.2h2.7l.4-3.2h-3.1V8.5c0-.9.3-1.6 1.6-1.6h1.7V4.1c-.3 0-1.3-.1-2.4-.1-2.4 0-4 1.5-4 4.1v2.5H7.8v3.2h2.6V22h3.1z"/>
                        </svg>
                    </button>
                </div>

            </div>

            <!-- Caption Bawah -->
            <p class="max-w-[380px] text-center text-[9.5px] leading-snug text-slate-400 mt-2.5 mb-0">
                Join thousands of ambitious candidates who trust Cakap to sharpen their interview skills. Create your account to start personalized practice sessions, get instant AI feedback, and build confidence for your next career move.
            </p>
        </section>

        <!-- ================= KOLOM KANAN: ILUSTRASI START GATE ================= -->
        <section class="hidden lg:block p-4 h-screen bg-white">
            <div class="relative w-full h-full rounded-[24px] overflow-hidden bg-gradient-to-b from-[#6BB5E8] via-[#A9DCF7] to-[#74B858] shadow-inner flex items-center justify-center">
                @if (file_exists(public_path('img/register-bg.png')))
                    <img
                        src="{{ asset('img/register-bg.png') }}"
                        alt="CAKAP! Start Journey Illustration"
                        class="w-full h-full object-cover"
                    >
                @else
                    <div class="absolute inset-0 bg-[radial-gradient(circle_at_60%_35%,rgba(255,255,255,0.92)_0%,rgba(255,255,255,0.4)_38%,transparent_65%)]"></div>
                    <div class="absolute bottom-0 inset-x-0 h-1/3 bg-gradient-to-t from-[#4E9A44] via-[#7CC45B] to-transparent"></div>
                    <img
                        src="{{ asset('img/maskot-1.png') }}"
                        alt="CAKAP! Mascot"
                        class="relative z-10 w-64 xl:w-72 h-auto object-contain drop-shadow-[0_24px_28px_rgba(6,30,62,0.28)]"
                    >
                @endif
            </div>
        </section>

    </main>

    <script>
        function toggleRegisterPassword() {
            const input = document.getElementById('password');
            const eyeOff = document.getElementById('reg-eye-off');
            const eyeOn = document.getElementById('reg-eye-on');

            if (input.type === 'password') {
                input.type = 'text';
                eyeOff.classList.add('hidden');
                eyeOn.classList.remove('hidden');
            } else {
                input.type = 'password';
                eyeOff.classList.remove('hidden');
                eyeOn.classList.add('hidden');
            }
        }

        function checkRegUsername(el) {
            const icon = document.getElementById('reg-username-valid');
            if (el.value.trim().length >= 3) {
                icon.classList.remove('hidden');
                icon.classList.add('flex');
            } else {
                icon.classList.add('hidden');
                icon.classList.remove('flex');
            }
        }

        function checkRegEmail(el) {
            const icon = document.getElementById('reg-email-valid');
            const isValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(el.value.trim());
            if (isValid) {
                icon.classList.remove('hidden');
                icon.classList.add('flex');
            } else {
                icon.classList.add('hidden');
                icon.classList.remove('flex');
            }
        }
    </script>
</body>
</html>