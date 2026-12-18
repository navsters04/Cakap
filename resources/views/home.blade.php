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
    <link rel="stylesheet" href="{{ asset('css/globals.css') }}">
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

        /* Efek Scroll Reveal (In & Out) */
        .reveal {
            opacity: 0;
            transform: translateY(28px) scale(0.98);
            transition: opacity 0.65s cubic-bezier(0.22, 1, 0.36, 1),
                        transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
            will-change: opacity, transform;
        }
        .reveal.is-visible {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
        .reveal-delay-1 { transition-delay: 80ms; }
        .reveal-delay-2 { transition-delay: 160ms; }
        .reveal-delay-3 { transition-delay: 240ms; }

        /* Efek melayang pelan untuk 4 kartu di Hero */
        @keyframes floatSlow {
            0%, 100% { transform: translateY(0px) rotate(var(--rot, 0deg)); }
            50%      { transform: translateY(-8px) rotate(var(--rot, 0deg)); }
        }
        .hero-float-1 { --rot: -3deg; animation: floatSlow 5.5s ease-in-out infinite; }
        .hero-float-2 { --rot: 3deg;  animation: floatSlow 6.2s ease-in-out 0.6s infinite; }
        .hero-float-3 { --rot: -2deg; animation: floatSlow 5.8s ease-in-out 1.2s infinite; }
        .hero-float-4 { --rot: 2deg;  animation: floatSlow 6.5s ease-in-out 0.3s infinite; }

        @media (prefers-reduced-motion: reduce) {
            .reveal { opacity: 1; transform: none; transition: none; }
            .hero-float-1, .hero-float-2, .hero-float-3, .hero-float-4 { animation: none; }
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
                <a href="#question-bank" class="hover:text-[#1264D6] no-underline transition-colors">Practice questions</a>
                <a href="#about-us" class="hover:text-[#1264D6] no-underline transition-colors">About us</a>
            </nav>

            <!-- Kanan: Profile saat Login / Start a session saat Guest -->
            <div class="flex items-center gap-4">
                <a href="#your-feedback" class="hidden sm:inline-block text-xs font-medium text-slate-500 hover:text-[#1264D6] no-underline transition-colors">
                    See sample feedback
                </a>

                @auth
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
                                    Dashboard Studio
                                </a>
                                <a href="{{ url('/profile') }}" class="flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-600 hover:bg-[#EFF6FF] hover:text-[#1264D6] no-underline transition-colors">
                                    Profile & History
                                </a>
                            </div>
                            <div class="border-t border-slate-100 pt-1">
                                <form action="{{ route('logout') }}" method="POST" class="m-0">
                                    @csrf
                                    <button type="submit" class="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 bg-transparent border-0 cursor-pointer text-left transition-colors">
                                        Log out
                                    </button>
                                </form>
                            </div>
                        </div>
                    </div>
                @else
                    <a href="{{ route('login') }}" class="px-4 py-2 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold no-underline transition-colors shadow-sm">
                        Start a session →
                    </a>
                @endauth
            </div>
        </div>
    </header>

    <!-- ================= 1. HERO SECTION ================= -->
    <div class="max-w-6xl mx-auto px-4 sm:px-6 pt-5 pb-14">
        <section class="relative overflow-hidden rounded-[28px] bg-hero-dots border border-slate-200/70 px-6 sm:px-12 py-14 sm:py-20">
            
            <!-- Floating Card 1: Yellow Sticky Note -->
            <div class="hero-card hidden lg:block absolute top-9 left-10 -rotate-3 w-48 bg-[#FEF08A] text-[#713F12] p-4 rounded-xl shadow-[0_12px_24px_rgba(15,23,42,0.08)] border border-yellow-300/70">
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

            <!-- Floating Card 2: Today's Practice -->
            <div class="hero-card hidden lg:block absolute top-10 right-10 rotate-3 w-56 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100">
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

            <!-- Floating Card 3: Your Recap -->
            <div class="hero-card hidden lg:block absolute bottom-9 left-10 -rotate-2 w-60 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100 space-y-2.5">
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

            <!-- Floating Card 4: 3 Core Tracks -->
            <div class="hero-card hidden lg:block absolute bottom-9 right-10 rotate-2 w-56 bg-white/95 backdrop-blur-sm p-4 rounded-2xl shadow-[0_14px_30px_rgba(15,23,42,0.07)] border border-slate-100">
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

            <!-- Konten Tengah Hero -->
            <div class="relative z-10 max-w-xl mx-auto text-center flex flex-col items-center">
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
    </div>

    <!-- ================= 2. HOW IT WORKS (2-COLUMN STEP LIST) ================= -->
    <section id="how-it-works" class="scroll-target max-w-6xl mx-auto px-4 sm:px-6 py-14 sm:py-20">
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
            
            <!-- Kolom Kiri -->
            <div class="lg:col-span-4 space-y-3">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    HOW IT WORKS
                </span>
                <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] leading-tight m-0">
                    One question.<br>
                    One answer.<br>
                    One thing to fix.
                </h2>
                <p class="text-xs sm:text-sm text-slate-500 leading-relaxed pt-1 m-0">
                    Every session stays focused, gives clear direction, and ends with a note you can use.
                </p>
            </div>

            <!-- Kolom Kanan: 3 Langkah Berbaris -->
            <div class="lg:col-span-8 divide-y divide-slate-100">
                
                <!-- Step 01 -->
                <div class="scroll-target py-6 first:pt-0 grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
                    <div class="md:col-span-5 space-y-1">
                        <span class="text-[10px] font-bold text-[#1264D6]">01</span>
                        <h3 class="text-sm font-bold text-[#0F172A] m-0">Pick a question</h3>
                        <p class="text-xs text-slate-500 m-0 leading-relaxed">
                            Choose a track and a question for your next interview.
                        </p>
                    </div>
                    <div class="md:col-span-7 rounded-xl bg-[#F4F7FB] border border-slate-200/60 p-4 space-y-1">
                        <p class="text-xs font-semibold text-[#0F172A] m-0">
                            Tell me about a complex workflow you simplified.
                        </p>
                        <p class="text-[10px] text-slate-400 m-0">
                            Product design · Question 2 of 5
                        </p>
                    </div>
                </div>

                <!-- Step 02 -->
                <div class="scroll-target py-6 grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
                    <div class="md:col-span-5 space-y-1">
                        <span class="text-[10px] font-bold text-[#1264D6]">02</span>
                        <h3 class="text-sm font-bold text-[#0F172A] m-0">Answer out loud or in text</h3>
                        <p class="text-xs text-slate-500 m-0 leading-relaxed">
                            Your AI interviewer follows up, like a real one would.
                        </p>
                    </div>
                    <div class="md:col-span-7 rounded-xl bg-[#F4F7FB] border border-slate-200/60 p-4 space-y-1.5">
                        <p class="text-xs font-medium text-[#0F172A] italic m-0 leading-relaxed">
                            "...instead of showing all twelve fields upfront, we used progressive disclosure..."
                        </p>
                        <p class="text-[10px] text-slate-500 m-0">
                            <span class="text-[#1264D6] font-semibold">Follow-up:</span> What pushback did you get from the rest of the team?
                        </p>
                    </div>
                </div>

                <!-- Step 03 -->
                <div class="scroll-target py-6 last:pb-0 grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
                    <div class="md:col-span-5 space-y-1">
                        <span class="text-[10px] font-bold text-[#1264D6]">03</span>
                        <h3 class="text-sm font-bold text-[#0F172A] m-0">Read your feedback</h3>
                        <p class="text-xs text-slate-500 m-0 leading-relaxed">
                            Review your clarity and pace, then try again.
                        </p>
                    </div>
                    <div class="md:col-span-7 rounded-xl bg-[#FEF3C7] border border-amber-200/80 p-4">
                        <p class="text-xs font-semibold text-[#78350F] m-0">
                            Next time: lead with user impact in your first 15 seconds.
                        </p>
                    </div>
                </div>

            </div>
        </div>
    </section>

    <!-- ================= 3. QUESTION BANK (DARK NAVY FULL-WIDTH) ================= -->
    <section id="question-bank" class="w-full bg-[#0F203E] text-white py-16 sm:py-20">
        <div class="scroll-target max-w-6xl mx-auto px-4 sm:px-6 space-y-8">
            
            <!-- Header & Tabs -->
            <div class="flex flex-col md:flex-row md:items-end justify-between gap-5">
                <div class="space-y-1.5">
                    <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#60A5FA]">
                        QUESTION BANK
                    </span>
                    <h2 class="text-2xl sm:text-3xl font-bold text-white m-0">
                        Questions for each track.
                    </h2>
                    <p class="text-xs text-slate-400 m-0">
                        Not sure where to begin? Start with the one marked Start here.
                    </p>
                </div>

                <!-- Dark Segmented Tabs -->
                <div class="inline-flex bg-[#182C4F] p-1 rounded-xl border border-white/10 self-start md:self-auto">
                    <button type="button" onclick="filterQuestions('design')" class="bank-tab px-4 py-2 rounded-lg bg-white text-[#0F203E] text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="design">
                        Product design
                    </button>
                    <button type="button" onclick="filterQuestions('engineering')" class="bank-tab px-4 py-2 rounded-lg bg-transparent text-slate-300 hover:text-white text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="engineering">
                        Engineering
                    </button>
                    <button type="button" onclick="filterQuestions('leadership')" class="bank-tab px-4 py-2 rounded-lg bg-transparent text-slate-300 hover:text-white text-xs font-semibold border-0 cursor-pointer transition-all" data-tab="leadership">
                        Leadership
                    </button>
                </div>
            </div>

            <!-- Grid Kartu Pertanyaan (Dark Mode) -->
            <div id="question-cards" class="grid grid-cols-1 md:grid-cols-3 gap-5">
                <!-- Di-render via JS -->
            </div>

        </div>
    </section>

    <!-- ================= 4. AFTER YOUR SESSION (FEEDBACK YOU CAN ACT ON) ================= -->
    <section id="your-feedback" class="scroll-target max-w-6xl mx-auto px-4 sm:px-6 py-16 sm:py-24">
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
            
            <!-- Kolom Kiri -->
            <div class="lg:col-span-5 space-y-4">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    AFTER YOUR SESSION
                </span>
                <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] leading-tight m-0">
                    Feedback you<br>can act on.
                </h2>
                <p class="text-xs sm:text-sm text-slate-500 leading-relaxed m-0">
                    Read back your answer, see what worked, and take one thing into your next rehearsal.
                </p>
                <div class="pt-2">
                    <a href="{{ Auth::check() ? route('dashboard') : route('login') }}" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold shadow-sm no-underline transition-colors">
                        Start a session →
                    </a>
                </div>
            </div>

            <!-- Kolom Kanan: Kartu Sample Recap -->
            <div class="lg:col-span-7 bg-white rounded-2xl border border-slate-200/80 shadow-[0_12px_32px_rgba(15,23,42,0.05)] p-6 sm:p-8 space-y-4">
                <span class="text-[10px] font-bold tracking-wider uppercase text-slate-400">
                    SAMPLE RECAP &nbsp;·&nbsp; PRODUCT DESIGN
                </span>

                <h3 class="text-base sm:text-lg font-bold text-[#0F172A] m-0 leading-snug">
                    Tell me about simplifying a complex workflow under tight constraints.
                </h3>

                <div class="rounded-xl bg-[#F4F7FB] border border-slate-100 p-4 text-xs sm:text-sm text-slate-600 leading-relaxed">
                    "When latency dropped 40%, I aligned design and backend on a three step flow cutting task time in half before Q3."
                </div>

                <p class="text-xs text-slate-500 m-0">
                    Clear STAR flow: situation, action, and result are all there.
                </p>

                <div class="rounded-xl bg-[#FEF3C7] border border-amber-200/80 p-4 space-y-0.5">
                    <p class="text-[10px] font-bold text-[#92400E] uppercase tracking-wider m-0">Try next</p>
                    <p class="text-xs font-medium text-[#78350F] m-0">
                        Lead with user impact in your first 15 seconds.
                    </p>
                </div>
            </div>

        </div>
    </section>

    <!-- ================= 5. ABOUT US (SOFT GRAY FULL-WIDTH) ================= -->
    <section id="about-us" class="w-full bg-[#F5F7FA] border-y border-slate-100 py-16 sm:py-20">
        <div class="scroll-target max-w-6xl mx-auto px-4 sm:px-6 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
            
            <div class="lg:col-span-5 space-y-3.5">
                <span class="text-[10px] font-bold tracking-[0.12em] uppercase text-[#1264D6]">
                    ABOUT US
                </span>
                <h2 class="text-2xl sm:text-3xl font-bold text-[#0F172A] leading-tight m-0">
                    Better interviews start<br>with a place to<br>practice.
                </h2>
                <p class="text-xs sm:text-sm text-slate-500 leading-relaxed m-0">
                    Cakap is an AI interview practice space. It helps you turn what you know into answers you can say with confidence.
                </p>
            </div>

            <div class="lg:col-span-7 divide-y divide-slate-200/80">
                <div class="py-4 first:pt-0">
                    <h3 class="text-sm font-bold text-[#0F172A] m-0">Practice, not pressure</h3>
                    <p class="text-xs text-slate-500 mt-1 mb-0">
                        Rehearse before the interview, at your own pace.
                    </p>
                </div>
                <div class="py-4">
                    <h3 class="text-sm font-bold text-[#0F172A] m-0">Feedback, not guesswork</h3>
                    <p class="text-xs text-slate-500 mt-1 mb-0">
                        See what worked and what to improve next.
                    </p>
                </div>
                <div class="py-4 last:pb-0">
                    <h3 class="text-sm font-bold text-[#0F172A] m-0">Your voice, not a script</h3>
                    <p class="text-xs text-slate-500 mt-1 mb-0">
                        Build clearer answers in your own words.
                    </p>
                </div>
            </div>

        </div>
    </section>

    <!-- ================= 6. FULL-WIDTH BLUE CTA BANNER ================= -->
    <section class="w-full bg-[#1565D8] py-20 sm:py-24 px-4 sm:px-6 text-center">
        <div class="scroll-target max-w-2xl mx-auto space-y-4">
            <h2 class="text-2xl sm:text-4xl font-bold text-white leading-tight m-0">
                Your next interview shouldn't<br>be your first rehearsal.
            </h2>
            <p class="text-xs sm:text-sm text-blue-100 m-0">
                Pick a question. Practice your answer. Know what to improve.
            </p>
            <div class="pt-3">
                <a href="{{ Auth::check() ? route('dashboard') : route('register') }}" class="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white hover:bg-blue-50 text-[#1264D6] text-xs font-bold no-underline transition-colors shadow-md">
                    Start a session →
                </a>
            </div>
        </div>
    </section>

    <!-- ================= 7. MINIMAL FOOTER ================= -->
    <footer class="scroll-target bg-white border-t border-slate-100">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-12 grid grid-cols-1 md:grid-cols-12 gap-8">
            <div class="md:col-span-5 space-y-2.5">
                <img src="{{ asset('img/logo.png') }}" alt="Cakap" class="h-7 w-auto object-contain">
                <p class="text-xs text-slate-400 m-0 leading-relaxed">
                    AI interview practice.<br>
                    Clear feedback. A stronger next answer.
                </p>
            </div>

            <div class="md:col-span-4 space-y-2">
                <p class="text-[10px] font-bold tracking-wider uppercase text-slate-400 m-0">PRACTICE</p>
                <div class="flex flex-col space-y-1.5 text-xs text-slate-600">
                    <a href="#how-it-works" class="hover:text-[#1264D6] no-underline">How it works</a>
                    <a href="#question-bank" class="hover:text-[#1264D6] no-underline">Question bank</a>
                    <a href="#about-us" class="hover:text-[#1264D6] no-underline">About us</a>
                </div>
            </div>
        </div>

        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-5 border-t border-slate-100 text-[11px] text-slate-400">
            &copy; cakap {{ date('Y') }}
        </div>
    </footer>

    <script>
        const practiceUrl = "{{ Auth::check() ? route('dashboard') : route('login') }}";

        const questionData = {
            design: [
                {
                    tag: 'Systems thinking',
                    title: 'Tell me about a complex workflow you simplified.',
                    desc: 'Practice explaining your decisions and impact.',
                    time: '3–4 min',
                    featured: true
                },
                {
                    tag: 'Alignment',
                    title: 'Tell me about a design decision you had to defend.',
                    desc: 'Practice making your case and handling pushback.',
                    time: '3 min',
                    featured: false
                },
                {
                    tag: 'Strategy',
                    title: 'How would you cut scope if your timeline halved?',
                    desc: 'Practice prioritizing what matters most.',
                    time: '3–4 min',
                    featured: false
                }
            ],
            engineering: [
                {
                    tag: 'Architecture',
                    title: 'Walk me through a performance bottleneck you fixed.',
                    desc: 'Practice explaining root-cause analysis and metrics.',
                    time: '4 min',
                    featured: true
                },
                {
                    tag: 'System design',
                    title: 'How do you design an API for sudden traffic spikes?',
                    desc: 'Practice discussing caching and fallback strategies.',
                    time: '4–5 min',
                    featured: false
                },
                {
                    tag: 'Collaboration',
                    title: 'Tell me about a technical debt trade-off you negotiated.',
                    desc: 'Practice balancing business risk and velocity.',
                    time: '3 min',
                    featured: false
                }
            ],
            leadership: [
                {
                    tag: 'Ownership',
                    title: 'Describe a project that went off-track and how you recovered.',
                    desc: 'Practice showing communication and accountability.',
                    time: '3–4 min',
                    featured: true
                },
                {
                    tag: 'Mentorship',
                    title: 'How have you helped a teammate grow through feedback?',
                    desc: 'Practice sharing context and measurable growth.',
                    time: '3 min',
                    featured: false
                },
                {
                    tag: 'Decision making',
                    title: 'Tell me about a high-stakes call with incomplete data.',
                    desc: 'Practice outlining risk trade-offs clearly.',
                    time: '3–4 min',
                    featured: false
                }
            ]
        };

        function filterQuestions(track) {
            const container = document.getElementById('question-cards');
            const items = questionData[track] || questionData.design;

            container.innerHTML = items.map(item => `
                <a href="${practiceUrl}" class="group rounded-2xl p-6 flex flex-col justify-between space-y-6 no-underline transition-all duration-300 ${item.featured ? 'bg-[#1D3B68] border border-[#3B82F6]/40 shadow-[0_12px_28px_rgba(0,0,0,0.22)]' : 'bg-[#162947] border border-white/10 hover:border-white/25 hover:bg-[#1A3155]'}">
                    <div class="space-y-2.5">
                        <span class="text-[10px] font-semibold tracking-wide ${item.featured ? 'text-[#93C5FD]' : 'text-slate-400'}">
                            ${item.tag}
                        </span>
                        <h3 class="text-sm sm:text-base font-bold text-white m-0 leading-snug">
                            ${item.title}
                        </h3>
                        <p class="text-xs text-slate-300/80 m-0 leading-relaxed">
                            ${item.desc}
                        </p>
                    </div>
                    <div class="flex items-end justify-between pt-2">
                        <div>
                            ${item.featured ? '<span class="block text-[10px] font-semibold text-[#60A5FA] mb-0.5">Start here</span>' : ''}
                            <span class="text-[11px] text-slate-400">${item.time}</span>
                        </div>
                        <span class="w-8 h-8 rounded-full flex items-center justify-center transition-transform duration-200 group-hover:translate-x-1 ${item.featured ? 'bg-white text-[#1264D6]' : 'bg-white/10 text-white group-hover:bg-white/20'}">
                            →
                        </span>
                    </div>
                </a>
            `).join('');

            // Animasi fade-in kartu saat ganti tab
            container.querySelectorAll(':scope > a').forEach((card, idx) => {
                card.classList.add('reveal', `reveal-delay-${(idx % 3) + 1}`);
                requestAnimationFrame(() => {
                    requestAnimationFrame(() => card.classList.add('is-visible'));
                });
            });

            // Update state tab aktif
            document.querySelectorAll('.bank-tab').forEach(btn => {
                if (btn.dataset.tab === track) {
                    btn.className = 'bank-tab px-4 py-2 rounded-lg bg-white text-[#0F203E] text-xs font-semibold border-0 cursor-pointer transition-all';
                } else {
                    btn.className = 'bank-tab px-4 py-2 rounded-lg bg-transparent text-slate-300 hover:text-white text-xs font-semibold border-0 cursor-pointer transition-all';
                }
            });
        }

        function initScrollAnimations() {
            // Efek melayang pelan untuk 4 kartu di Hero
            document.querySelectorAll('.hero-card').forEach((card, i) => {
                card.classList.add(`hero-float-${i + 1}`);
            });

            // Target scroll in & out
            const targets = document.querySelectorAll('.scroll-target');
            targets.forEach(el => el.classList.add('reveal'));

            const observer = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('is-visible');
                    } else {
                        entry.target.classList.remove('is-visible');
                    }
                });
            }, {
                threshold: 0.12,
                rootMargin: '0px 0px -40px 0px'
            });

            targets.forEach(el => observer.observe(el));
        }

        function toggleHomeProfileMenu() {
            const dropdown = document.getElementById('home-profile-dropdown');
            if (dropdown) dropdown.classList.toggle('hidden');
        }

        document.addEventListener('click', function (e) {
            const wrapper = document.getElementById('home-profile-wrapper');
            const dropdown = document.getElementById('home-profile-dropdown');
            if (wrapper && dropdown && !wrapper.contains(e.target)) {
                dropdown.classList.add('hidden');
            }
        });

        document.addEventListener('DOMContentLoaded', () => {
            filterQuestions('design');
            initScrollAnimations();
        });
    </script>
</body>
</html>