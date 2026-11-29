<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Cakap - A little practice. A better interview. Rehearse with an AI interviewer and get clear feedback.">
    <title>Cakap | AI Interview Practice</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Caveat:wght@600&family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="{{ asset('css/global.css') }}">
    <link rel="stylesheet" href="{{ asset('css/styleguide.css') }}">
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        tailwind.config = {
            corePlugins: { preflight: false },
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Poppins', 'sans-serif'],
                        handwriting: ['Caveat', 'cursive']
                    }
                }
            }
        };
    </script>
    <style>
        *, *::before, *::after, html, body {
            box-sizing: border-box;
            font-family: 'Poppins', sans-serif !important;
        }
        .font-note {
            font-family: 'Caveat', cursive !important;
        }
        .bg-hero-dots {
            background-color: #F4F8FE;
            background-image: radial-gradient(#CBD9EE 1.15px, transparent 1.15px);
            background-size: 20px 20px;
        }
    </style>
</head>
<body class="bg-white text-[#0F172A] m-0 p-0 antialiased">

    <!-- ================= TOP NAVBAR ================= -->
    <header class="sticky top-0 z-50 bg-white/90 backdrop-blur-md border-b border-slate-100">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
            
            <!-- Kiri: Logo + Tagline -->
            <div class="flex items-center gap-3.5">
                <a href="{{ url('/') }}" class="inline-flex items-center no-underline">
                    <img src="{{ asset('img/logo.png') }}" alt="Cakap" class="h-7 sm:h-8 w-auto object-contain">
                </a>
                <span class="hidden sm:inline-block h-4 w-[1px] bg-slate-200"></span>
                <span class="hidden sm:inline-block text-xs text-slate-400 font-normal">
                    A place to practice.
                </span>
            </div>

            <!-- Tengah: Navigasi Section -->
            <nav class="hidden md:flex items-center gap-7 text-xs font-medium text-slate-600">
                <a href="#how-it-works" class="hover:text-[#1264D6] no-underline transition-colors">How it works</a>
                <a href="#question-bank" class="hover:text-[#1264D6] no-underline transition-colors">Question bank</a>
                <a href="#your-recap" class="hover:text-[#1264D6] no-underline transition-colors">Your recap</a>
            </nav>

            <!-- Kanan: Tampilan Profile saat Login / Start Practicing saat Guest -->
            <div class="flex items-center gap-4">
                @auth
                    <a href="{{ route('dashboard') }}" class="hidden sm:inline-block text-xs font-medium text-slate-500 hover:text-[#1264D6] no-underline transition-colors">
                        Dashboard
                    </a>

                    <!-- Pill Profile + Dropdown -->
                    <div class="relative" id="home-profile-wrapper">
                        <button
                            type="button"
                            onclick="toggleHomeProfileMenu()"
                            class="flex items-center gap-2.5 pl-1.5 pr-3 py-1 rounded-full bg-white border border-slate-200 hover:border-[#1264D6]/50 shadow-xs transition-all cursor-pointer"
                        >
                            <div class="w-7 h-7 rounded-full bg-[#EFF6FF] text-[#1264D6] font-bold text-xs flex items-center justify-center uppercase">
                                {{ substr(Auth::user()->first_name ?: Auth::user()->username, 0, 1) }}
                            </div>
                            <span class="text-xs font-semibold text-[#0F172A] max-w-[110px] truncate">
                                {{ Auth::user()->first_name ?: Auth::user()->username }}
                            </span>
                            <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5"/>
                            </svg>
                        </button>

                        <!-- Dropdown Menu Profile -->
                        <div id="home-profile-dropdown" class="hidden absolute right-0 mt-2 w-52 bg-white rounded-2xl border border-slate-100 shadow-[0_14px_34px_rgba(15,23,42,0.12)] py-2 z-50">
                            <div class="px-4 py-2 border-b border-slate-100">
                                <p class="text-xs font-bold text-[#0F172A] m-0 truncate">
                                    {{ Auth::user()->first_name }} {{ Auth::user()->last_name }}
                                </p>
                                <p class="text-[10px] text-slate-400 m-0 truncate">
                                    {{ Auth::user()->email }}
                                </p>
                            </div>

                            <div class="py-1">
                                <a href="{{ route('dashboard') }}" class="flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-600 hover:bg-[#EFF6FF] hover:text-[#1264D6] no-underline transition-colors">
                                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z"/>
                                    </svg>
                                    <span>Dashboard Studio</span>
                                </a>

                                <a href="{{ url('/profile') }}" class="flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-600 hover:bg-[#EFF6FF] hover:text-[#1264D6] no-underline transition-colors">
                                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                                        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"/>
                                    </svg>
                                    <span>Profile & History</span>
                                </a>
                            </div>

                            <div class="border-t border-slate-100 pt-1">
                                <form action="{{ route('logout') }}" method="POST" class="m-0">
                                    @csrf
                                    <button type="submit" class="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 bg-transparent border-0 cursor-pointer text-left transition-colors">
                                        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                                            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9"/>
                                        </svg>
                                        <span>Log out</span>
                                    </button>
                                </form>
                            </div>
                        </div>
                    </div>
                @else
                    <a href="#your-recap" class="hidden sm:inline-block text-xs font-medium text-slate-500 hover:text-[#0F172A] no-underline transition-colors">
                        Sample recap
                    </a>
                    <a href="{{ route('login') }}" class="px-4 py-2 rounded-xl bg-white border border-slate-200 hover:border-[#1264D6] text-[#0F172A] hover:text-[#1264D6] text-xs font-semibold no-underline transition-colors shadow-sm">
                        Start practicing →
                    </a>
                @endauth
            </div>
        </div>
    </header>

    <main class="max-w-6xl mx-auto px-4 sm:px-6 pt-5 pb-16 space-y-16">

        <!-- ================= HERO CANVAS + FLOATING CARDS ================= -->
        <section class="relative overflow-hidden rounded-[28px] bg-hero-dots border border-slate-200/70 px-6 sm:px-12 py-14 sm:py-20">
            
            <!-- Floating Card 1 (Kiri Atas): Yellow Sticky Note -->
            <div class="hidden lg:block absolute top-9 left-10 -rotate-3 w-48 bg-[#FEF08A] text-[#713F12] p-4 rounded-xl shadow-[0_12px_24px_rgba(15,23,42,0.08)] border border-yellow-300/70">
                <span class="block w-2.5 h-2.5 rounded-full bg-red-500 mx-auto -mt-2 mb-1.5 shadow-sm"></span>
                <p class="font-note text-lg leading-snug m-0">
                    Breathe, use STAR, and lead with clear outcomes.
                </p>
                <div class="mt-3 -mb-7 ml-auto w-7 h-7 rounded-lg bg-[#1264D6] text-white flex items-center justify-center shadow-md rotate-6">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5"/>
                    </svg>
                </div>
            </div>

            <!-- Floating Card 2 (Kanan Atas): Today's Practice -->
            <div class="hidden lg:block absolute top-10 right-10 rotate-3 w-56 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100">
                <div class="w-7 h-7 rounded-full bg-slate-50 border border-slate-200 flex items-center justify-center text-slate-600 -mt-7 mb-2 shadow-sm">
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                </div>
                <span class="text-[9px] font-bold tracking-wider uppercase text-[#1264D6]">SYSTEMS THINKING</span>
                <p class="text-xs font-bold text-[#0F172A] mt-0.5 mb-0">Today's Practice</p>
                <p class="text-[10px] text-slate-400 mt-0.5 mb-2.5">Product Design · Q2 / 05</p>
                <div class="px-2.5 py-1 rounded-lg bg-[#EFF6FF] text-[#1264D6] text-[10px] font-semibold inline-flex items-center gap-1.5">
                    <span>●</span> 02:45 · At your pace
                </div>
            </div>

            <!-- Floating Card 3 (Kiri Bawah): Your Recap -->
            <div class="hidden lg:block absolute bottom-9 left-10 -rotate-2 w-60 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100 space-y-2.5">
                <p class="text-[10px] font-semibold text-slate-400 m-0">Your recap</p>
                <div class="p-2 rounded-xl bg-slate-50 border border-slate-100">
                    <div class="flex items-center justify-between text-[10px] font-semibold text-[#0F172A] mb-1">
                        <span>Clarity & STAR structure</span>
                        <span class="text-[#1264D6]">91%</span>
                    </div>
                    <div class="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
                        <div class="h-full bg-[#1264D6] rounded-full" style="width: 91%"></div>
                    </div>
                </div>
                <div class="p-2 rounded-xl bg-slate-50 border border-slate-100">
                    <div class="flex items-center justify-between text-[10px] font-semibold text-[#0F172A] mb-1">
                        <span>Confidence + composure</span>
                        <span class="text-[#1264D6]">94%</span>
                    </div>
                    <div class="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
                        <div class="h-full bg-[#0FB2D2] rounded-full" style="width: 94%"></div>
                    </div>
                </div>
                <p class="text-[9px] text-slate-400 m-0">138 words/min · in your zone</p>
            </div>

            <!-- Floating Card 4 (Kanan Bawah): 3 Core Tracks -->
            <div class="hidden lg:block absolute bottom-9 right-10 rotate-2 w-56 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100">
                <p class="text-[10px] font-semibold text-slate-500 text-center mt-0 mb-3">3 Core Tracks</p>
                <div class="grid grid-cols-3 gap-2 text-center">
                    <div class="flex flex-col items-center gap-1">
                        <div class="w-9 h-9 rounded-xl bg-[#EFF6FF] text-[#1264D6] flex items-center justify-center">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M9.53 16.122a3 3 0 00-5.78 1.128 2.25 2.25 0 01-2.4 2.245 4.5 4.5 0 008.4-2.245c0-.399-.078-.78-.22-1.128zm0 0a15.998 15.998 0 003.388-1.62m-5.043-.025a15.994 15.994 0 011.622-3.395m3.42 3.42a15.995 15.995 0 004.764-4.648l3.876-5.814a1.151 1.151 0 00-1.597-1.597L14.146 6.32a15.996 15.996 0 00-4.649 4.763m3.42 3.42a6.776 6.776 0 00-3.42-3.42"/>
                            </svg>
                        </div>
                        <span class="text-[9px] font-medium text-slate-500">Design</span>
                    </div>
                    <div class="flex flex-col items-center gap-1">
                        <div class="w-9 h-9 rounded-xl bg-[#EFF6FF] text-[#1264D6] flex items-center justify-center">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M17.25 6.75L22.5 12l-5.25 5.25m-10.5 0L1.5 12l5.25-5.25m7.5-3l-4.5 16.5"/>
                            </svg>
                        </div>
                        <span class="text-[9px] font-medium text-slate-500">Engineering</span>
                    </div>
                    <div class="flex flex-col items-center gap-1">
                        <div class="w-9 h-9 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M12 18.75a6 6 0 006-6v-1.5m-6 7.5a6 6 0 01-6-6v-1.5m6 7.5v3.75m-3.75 0h7.5M12 15.75a3 3 0 01-3-3V4.5a3 3 0 116 0v8.25a3 3 0 01-3 3z"/>
                            </svg>
                        </div>
                        <span class="text-[9px] font-medium text-slate-500">Leadership</span>
                    </div>
                </div>
            </div>

            <!-- Konten Tengah Hero (Dengan Maskot Cakap di Tengah) -->
            <div class="relative z-10 max-w-xl mx-auto text-center flex flex-col items-center">
                <!-- Mascot Badge -->
                <div class="mb-4 flex items-center justify-center">
                    <img
                        src="{{ asset('img/maskot-1.png') }}"
                        alt="Cakap Mascot"
                        class="w-20 h-20 sm:w-24 sm:h-24 object-contain drop-shadow-[0_12px_22px_rgba(18,100,214,0.22)] hover:scale-105 transition-transform duration-300"
                    >
                </div>

                <span class="text-[10px] font-bold tracking-[0.14em] uppercase text-[#1264D6] mb-2">
                    AI INTERVIEW PRACTICE
                </span>

                <h1 class="text-3xl sm:text-5xl font-bold tracking-tight text-[#0F172A] leading-[1.15] m-0">
                    A little practice.<br>
                    <span class="text-slate-400">A better interview.</span>
                </h1>

                <p class="text-xs sm:text-sm text-slate-500 max-w-md mt-4 mb-7 leading-relaxed">
                    Rehearse with an AI interviewer and get clear feedback before the real thing.
                </p>

                <div class="flex flex-wrap items-center justify-center gap-3">
                    <a href="{{ Auth::check() ? route('dashboard') : route('register') }}" class="px-6 py-3 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold shadow-[0_8px_20px_rgba(18,100,214,0.28)] no-underline transition-all">
                        Start a session →
                    </a>
                    <a href="#question-bank" class="px-6 py-3 rounded-xl bg-white hover:bg-slate-50 text-[#0F172A] border border-slate-200 text-xs font-semibold no-underline transition-colors">
                        Explore questions ↓
                    </a>
                </div>

                <p class="text-[10px] text-slate-400 mt-5 mb-0">
                    Voice or text &nbsp;·&nbsp; Smart follow-ups &nbsp;·&nbsp; At your pace
                </p>
            </div>
        </section>

        <!-- ================= TRACK BAR ================= -->
        <div class="flex flex-col sm:flex-row items-center justify-between gap-4 py-3 border-y border-slate-100">
            <span class="text-[10px] font-semibold tracking-[0.12em] uppercase text-slate-400">
                BUILT AROUND YOUR NEXT STEP
            </span>
            <div class="flex items-center gap-2 text-xs font-medium">
                <button type="button" onclick="filterQuestions('design')" class="track-pill px-3.5 py-1.5 rounded-lg bg-[#EFF6FF] text-[#1264D6] font-semibold border-0 cursor-pointer transition-colors" data-track="design">
                    Product design
                </button>
                <span class="text-slate-300">/</span>
                <button type="button" onclick="filterQuestions('engineering')" class="track-pill px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 hover:text-[#0F172A] border-0 cursor-pointer transition-colors" data-track="engineering">
                    Engineering
                </button>
                <span class="text-slate-300">/</span>
                <button type="button" onclick="filterQuestions('leadership')" class="track-pill px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 hover:text-[#0F172A] border-0 cursor-pointer transition-colors" data-track="leadership">
                    Leaderships
                </button>
            </div>
        </div>

        <!-- ================= HOW IT WORKS ================= -->
        <section id="how-it-works" class="space-y-6">
            <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    HOW IT WORKS
                </span>
                <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] m-0">
                    Room to get better.
                </h2>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
                <!-- Step 01 -->
                <div class="rounded-2xl bg-[#F8FAFC] border border-slate-200/70 p-6 space-y-4">
                    <div class="flex items-center justify-between">
                        <span class="px-2.5 py-1 rounded-md bg-[#E0ECFF] text-[#1264D6] text-[10px] font-bold">01</span>
                        <span class="text-[9px] font-semibold tracking-wider uppercase text-slate-400">FOCUS</span>
                    </div>
                    <div>
                        <h3 class="text-base font-bold text-[#0F172A] m-0">Choose your focus</h3>
                        <p class="text-xs text-slate-500 mt-1.5 mb-0 leading-relaxed">
                            Pick a role and prompt that match your next interview.
                        </p>
                    </div>
                </div>

                <!-- Step 02 -->
                <div class="rounded-2xl bg-[#F8FAFC] border border-slate-200/70 p-6 space-y-4">
                    <div class="flex items-center justify-between">
                        <span class="px-2.5 py-1 rounded-md bg-[#E0ECFF] text-[#1264D6] text-[10px] font-bold">02</span>
                        <span class="text-[9px] font-semibold tracking-wider uppercase text-slate-400">DIALOGUE</span>
                    </div>
                    <div>
                        <h3 class="text-base font-bold text-[#0F172A] m-0">Talk it through</h3>
                        <p class="text-xs text-slate-500 mt-1.5 mb-0 leading-relaxed">
                            Answer by voice or text with live AI follow-ups.
                        </p>
                    </div>
                </div>

                <!-- Step 03 -->
                <div class="rounded-2xl bg-[#F8FAFC] border border-slate-200/70 p-6 space-y-4">
                    <div class="flex items-center justify-between">
                        <span class="px-2.5 py-1 rounded-md bg-[#E0ECFF] text-[#1264D6] text-[10px] font-bold">03</span>
                        <span class="text-[9px] font-semibold tracking-wider uppercase text-slate-400">RECAP</span>
                    </div>
                    <div>
                        <h3 class="text-base font-bold text-[#0F172A] m-0">Know what to work on</h3>
                        <p class="text-xs text-slate-500 mt-1.5 mb-0 leading-relaxed">
                            Get instant notes on clarity, pace, and one next step.
                        </p>
                    </div>
                </div>
            </div>
        </section>

        <!-- ================= INSIDE A PRACTICE (STUDIO PREVIEW) ================= -->
        <section class="rounded-[28px] bg-[#EBF2FC] border border-blue-100 p-6 sm:p-10 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            
            <!-- Kolom Kiri -->
            <div class="lg:col-span-5 space-y-4">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    INSIDE A PRACTICE
                </span>
                <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] leading-tight m-0">
                    Less pressure.<br>
                    <span class="text-slate-400">More perspective.</span>
                </h2>
                <p class="text-xs sm:text-sm text-slate-600 leading-relaxed m-0">
                    Speak naturally. Your AI interviewer listens, probes deeper, and cues you as you go.
                </p>
                <div class="pt-2 space-y-2.5">
                    <p class="text-[9px] font-bold tracking-[0.12em] uppercase text-slate-400 m-0">
                        AT YOUR OWN PACE
                    </p>
                    <a href="{{ Auth::check() ? route('dashboard') : route('login') }}" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold shadow-sm no-underline transition-colors">
                        Open the studio →
                    </a>
                </div>
            </div>

            <!-- Kolom Kanan: Kartu Live Session -->
            <div class="lg:col-span-7 bg-white rounded-2xl border border-slate-200/80 shadow-[0_14px_34px_rgba(15,23,42,0.06)] p-5 sm:p-7 space-y-5">
                <div class="flex items-center justify-between">
                    <span class="text-[10px] font-semibold tracking-wider uppercase text-slate-400">
                        LIVE SESSION &nbsp;|&nbsp; PRODUCT DESIGN
                    </span>
                    <span class="px-2.5 py-1 rounded-lg bg-[#EFF6FF] text-[#1264D6] text-[10px] font-bold">
                        02:45
                    </span>
                </div>

                <div>
                    <span class="text-[10px] font-bold tracking-wider uppercase text-[#1264D6]">
                        Q2 / 05 &nbsp;·&nbsp; SYSTEMS THINKING
                    </span>
                    <h3 class="text-base sm:text-lg font-bold text-[#0F172A] mt-1 mb-0 leading-snug">
                        Tell me about simplifying a complex workflow under tight constraints.
                    </h3>
                </div>

                <!-- Box Transkrip -->
                <div class="rounded-xl bg-[#F8FAFC] border border-slate-100 p-3.5 text-xs text-slate-500 italic leading-relaxed">
                    "...instead of showing all twelve fields upfront, we used progressive disclosure..."
                </div>

                <!-- 3 Metrik Evaluasi -->
                <div class="grid grid-cols-3 gap-4 pt-2 border-t border-slate-100">
                    <div>
                        <p class="text-xl sm:text-2xl font-bold text-[#0F172A] m-0">91%</p>
                        <p class="text-[9px] font-semibold tracking-wider uppercase text-slate-400 mt-0.5 mb-0">CLARITY</p>
                    </div>
                    <div>
                        <p class="text-xl sm:text-2xl font-bold text-[#0F172A] m-0">94%</p>
                        <p class="text-[9px] font-semibold tracking-wider uppercase text-slate-400 mt-0.5 mb-0">COMPOSURE</p>
                    </div>
                    <div>
                        <p class="text-xl sm:text-2xl font-bold text-[#0F172A] m-0">138</p>
                        <p class="text-[9px] font-semibold tracking-wider uppercase text-slate-400 mt-0.5 mb-0">WORDS / MIN</p>
                    </div>
                </div>

                <div class="flex items-center justify-between pt-2 text-[11px]">
                    <span class="text-slate-400">AI follow-up ready</span>
                    <a href="{{ Auth::check() ? route('dashboard') : route('login') }}" class="font-semibold text-[#1264D6] hover:text-[#0B4FB0] no-underline">
                        Try this question →
                    </a>
                </div>
            </div>
        </section>

        <!-- ================= QUESTION BANK ================= -->
        <section id="question-bank" class="space-y-6">
            <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                <div>
                    <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                        QUESTION BANK
                    </span>
                    <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] mt-1 mb-0">
                        Pick a scenario that fits.
                    </h2>
                </div>

                <!-- Filter Tabs -->
                <div class="inline-flex bg-[#F1F5F9] p-1 rounded-xl self-start sm:self-auto">
                    <button type="button" onclick="filterQuestions('design')" class="bank-tab px-3.5 py-1.5 rounded-lg bg-white text-[#1264D6] shadow-xs text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="design">
                        Product design
                    </button>
                    <button type="button" onclick="filterQuestions('engineering')" class="bank-tab px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="engineering">
                        Engineering
                    </button>
                    <button type="button" onclick="filterQuestions('leadership')" class="bank-tab px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="leadership">
                        Leadership
                    </button>
                </div>
            </div>

            <!-- Grid Kartu Pertanyaan -->
            <div id="question-cards" class="grid grid-cols-1 md:grid-cols-3 gap-5">
                <!-- Cards di-render via JS -->
            </div>
        </section>

        <!-- ================= A MOMENT FROM A SESSION (RECAP HIGHLIGHT) ================= -->
        <section id="your-recap" class="rounded-[24px] bg-[#F8FAFC] border border-slate-200/80 p-6 sm:p-9 space-y-6">
            <div class="flex items-center justify-between gap-2">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    A MOMENT FROM A SESSION
                </span>
                <span class="px-3 py-1 rounded-full bg-white border border-slate-200 text-[10px] font-medium text-slate-500">
                    Sample highlight
                </span>
            </div>

            <blockquote class="m-0 text-lg sm:text-2xl font-bold text-[#0F172A] leading-snug max-w-3xl">
                "When latency dropped 40%, I aligned design and backend on a three step flow cutting task time in half before Q3."
            </blockquote>

            <div class="flex flex-wrap items-center justify-between gap-3 pb-5 border-b border-slate-200/80">
                <span class="text-[10px] font-semibold tracking-wider uppercase text-slate-400">
                    04:18 &nbsp;|&nbsp; PRACTICE TRANSCRIPT
                </span>
                <div class="flex items-center gap-2">
                    <span class="px-3 py-1 rounded-full bg-[#EFF6FF] text-[#1264D6] text-[10px] font-semibold">
                        Projection · 92%
                    </span>
                    <span class="px-3 py-1 rounded-full bg-white border border-slate-200 text-slate-600 text-[10px] font-medium">
                        Clear STAR flow
                    </span>
                </div>
            </div>

            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <p class="text-xs text-slate-500 m-0">
                    <strong class="text-[#0F172A]">Next step:</strong> Lead with user impact in your first 10 seconds.
                </p>
                <a href="{{ Auth::check() ? route('dashboard') : route('login') }}" class="self-start sm:self-auto px-4 py-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-[#0F172A] text-xs font-semibold no-underline transition-colors">
                    Practice another →
                </a>
            </div>
        </section>

    </main>

    <!-- ================= FOOTER ================= -->
    <footer class="border-t border-slate-100 bg-white">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-12 grid grid-cols-1 md:grid-cols-12 gap-8">
            <div class="md:col-span-5 space-y-2.5">
                <img src="{{ asset('img/logo.png') }}" alt="Cakap" class="h-7 w-auto object-contain">
                <p class="text-xs text-slate-400 m-0 leading-relaxed">
                    A place to practice.<br>
                    Made for your next step.
                </p>
            </div>

            <div class="md:col-span-3 space-y-2">
                <p class="text-[10px] font-bold tracking-wider uppercase text-slate-400 m-0">PRACTICE</p>
                <div class="flex flex-col space-y-1.5 text-xs text-slate-600">
                    <a href="#how-it-works" class="hover:text-[#1264D6] no-underline">How it works</a>
                    <a href="#question-bank" class="hover:text-[#1264D6] no-underline">Question bank</a>
                    <a href="#your-recap" class="hover:text-[#1264D6] no-underline">Your recap</a>
                </div>
            </div>

            <div class="md:col-span-4 space-y-3">
                <p class="text-[10px] font-bold tracking-wider uppercase text-[#1264D6] m-0">TAKE YOUR FIRST STEP</p>
                <p class="text-sm font-bold text-[#0F172A] m-0">Make your next impression count.</p>
                <a href="{{ Auth::check() ? route('dashboard') : route('register') }}" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold no-underline transition-colors">
                    Start practicing →
                </a>
            </div>
        </div>

        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-5 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-slate-400">
            <span>&copy; cakap {{ date('Y') }}</span>
            <span>Your space to practice, compose, and prepare.</span>
        </div>
    </footer>

    <script>
        const practiceUrl = "{{ Auth::check() ? route('dashboard') : route('login') }}";

        const questionData = {
            design: [
                {
                    tag: 'SYSTEMS THINKING',
                    title: 'Tell me about simplifying a complex workflow under tight constraints.',
                    desc: 'Cover the constraint, trade-off, and user impact.',
                    time: 'Target: 3–4 min'
                },
                {
                    tag: 'ALIGNMENT',
                    title: 'Share a design decision stakeholders pushed back on and how you resolved it.',
                    desc: 'Show how you tested assumptions and built consensus.',
                    time: 'Target: 3 min'
                },
                {
                    tag: 'STRATEGY',
                    title: 'How do you cut scope when a launch timeline shrinks by half?',
                    desc: 'Explain how you protected the core user path.',
                    time: 'Target: 3–4 min'
                }
            ],
            engineering: [
                {
                    tag: 'ARCHITECTURE',
                    title: 'Walk me through a performance bottleneck you diagnosed and fixed in production.',
                    desc: 'Highlight metrics before/after and root-cause analysis.',
                    time: 'Target: 4 min'
                },
                {
                    tag: 'SYSTEM DESIGN',
                    title: 'How do you design an API to handle sudden traffic spikes gracefully?',
                    desc: 'Discuss caching, rate limiting, and fallback strategies.',
                    time: 'Target: 4–5 min'
                },
                {
                    tag: 'COLLABORATION',
                    title: 'Tell me about a technical debt trade-off you negotiated with product.',
                    desc: 'Explain business risk vs. engineering velocity.',
                    time: 'Target: 3 min'
                }
            ],
            leadership: [
                {
                    tag: 'OWNERSHIP',
                    title: 'Describe a project that went off-track and how you brought the team back.',
                    desc: 'Focus on communication, prioritization, and accountability.',
                    time: 'Target: 3–4 min'
                },
                {
                    tag: 'MENTORSHIP',
                    title: 'How have you helped a teammate level up through constructive feedback?',
                    desc: 'Share the context, approach, and measurable growth.',
                    time: 'Target: 3 min'
                },
                {
                    tag: 'DECISION MAKING',
                    title: 'Tell me about making a high-stakes call with incomplete information.',
                    desc: 'Outline how you weighed risks and aligned stakeholders.',
                    time: 'Target: 3–4 min'
                }
            ]
        };

        function filterQuestions(track) {
            const container = document.getElementById('question-cards');
            const items = questionData[track] || questionData.design;

            container.innerHTML = items.map(item => `
                <div class="rounded-2xl bg-white border border-slate-200/80 p-6 shadow-xs hover:shadow-md hover:border-[#1264D6]/40 transition-all flex flex-col justify-between space-y-5">
                    <div class="space-y-2.5">
                        <span class="inline-block px-2.5 py-1 rounded-md bg-[#EFF6FF] text-[#1264D6] text-[9px] font-bold tracking-wider uppercase">
                            ${item.tag}
                        </span>
                        <h3 class="text-sm sm:text-base font-bold text-[#0F172A] m-0 leading-snug">
                            ${item.title}
                        </h3>
                        <p class="text-xs text-slate-400 m-0 leading-relaxed">
                            ${item.desc}
                        </p>
                    </div>
                    <div class="pt-3 border-t border-slate-100 flex items-center justify-between text-[11px]">
                        <span class="text-slate-400">${item.time}</span>
                        <a href="${practiceUrl}" class="font-semibold text-[#1264D6] hover:text-[#0B4FB0] no-underline">
                            Practice this →
                        </a>
                    </div>
                </div>
            `).join('');

            document.querySelectorAll('.bank-tab').forEach(btn => {
                if (btn.dataset.tab === track) {
                    btn.className = 'bank-tab px-3.5 py-1.5 rounded-lg bg-white text-[#1264D6] shadow-xs text-xs font-semibold border-0 cursor-pointer transition-all';
                } else {
                    btn.className = 'bank-tab px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 hover:text-[#0F172A] text-xs font-semibold border-0 cursor-pointer transition-all';
                }
            });

            document.querySelectorAll('.track-pill').forEach(pill => {
                if (pill.dataset.track === track) {
                    pill.className = 'track-pill px-3.5 py-1.5 rounded-lg bg-[#EFF6FF] text-[#1264D6] font-semibold border-0 cursor-pointer transition-colors';
                } else {
                    pill.className = 'track-pill px-3.5 py-1.5 rounded-lg bg-transparent text-slate-500 hover:text-[#0F172A] border-0 cursor-pointer transition-colors';
                }
            });
        }

        function toggleHomeProfileMenu() {
            const dropdown = document.getElementById('home-profile-dropdown');
            if (dropdown) {
                dropdown.classList.toggle('hidden');
            }
        }

        document.addEventListener('click', function (e) {
            const wrapper = document.getElementById('home-profile-wrapper');
            const dropdown = document.getElementById('home-profile-dropdown');
            if (wrapper && dropdown && !wrapper.contains(e.target)) {
                dropdown.classList.add('hidden');
            }
        });

        document.addEventListener('DOMContentLoaded', () => filterQuestions('design'));
    </script>
</body>
</html>