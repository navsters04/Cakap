<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="Practice Studio - Choose an interview | Cakap">
    <title>Practice Studio | Cakap</title>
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
        /* Fix wajib untuk preflight: false agar semua border & divide Tailwind muncul sempurna */
        *, *::before, *::after {
            box-sizing: border-box;
            border: 0 solid #e2e8f0;
            font-family: 'Poppins', sans-serif !important;
        }
        html, body, select, button {
            font-family: 'Poppins', sans-serif !important;
        }
        html, body {
            height: auto !important;
            min-height: 100%;
        }

        /* Animasi masuk halaman & ganti role */
        @keyframes fadeSlideUp {
            from {
                opacity: 0;
                transform: translateY(14px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .animate-enter {
            opacity: 0;
            animation: fadeSlideUp 0.5s cubic-bezier(0.22, 1, 0.36, 1) forwards;
        }
        .delay-1 { animation-delay: 60ms; }
        .delay-2 { animation-delay: 120ms; }
        .delay-3 { animation-delay: 180ms; }
        .delay-4 { animation-delay: 240ms; }

        /* Animasi pop-in untuk ringkasan bawah */
        @keyframes summaryPop {
            0%   { opacity: 0.4; transform: translateY(4px); }
            100% { opacity: 1;   transform: translateY(0); }
        }
        .animate-summary {
            animation: summaryPop 0.25s ease-out forwards;
        }

        /* Springy transition untuk titik radio */
        .radio-inner {
            transition: transform 0.28s cubic-bezier(0.34, 1.56, 0.64, 1), opacity 0.2s ease;
        }
    </style>
</head>
<body class="bg-white text-[#0F172A] m-0 p-0 antialiased min-h-screen flex flex-col lg:flex-row">

    <!-- ================= SIDEBAR KIRI (STICKY) ================= -->
    <aside class="w-full lg:w-[240px] shrink-0 bg-[#F8FAFC] border-b lg:border-b-0 lg:border-r border-slate-200/80 flex flex-col justify-between p-5 lg:sticky lg:top-0 lg:h-screen">
        <div>
            <!-- Logo & Tagline -->
            <div class="pb-5 border-b border-slate-200/80">
                <a href="{{ url('/') }}" class="inline-flex items-center no-underline group">
                    <img src="{{ asset('img/logo.png') }}" alt="Cakap" class="h-7 w-auto object-contain transition-transform duration-200 group-hover:scale-105">
                </a>
                <p class="text-[11px] text-slate-400 mt-1.5 mb-0">
                    A place to practice.
                </p>
            </div>

            <!-- Menu Navigasi Studio -->
            <nav class="mt-5 space-y-1.5">
                <a href="{{ route('dashboard') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-[#EAF2FF] text-[#1264D6] text-xs font-semibold no-underline transition-all duration-200">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-9a2.25 2.25 0 00-2.25-2.25h-9A2.25 2.25 0 002.25 7.5v9a2.25 2.25 0 002.25 2.25z"/>
                    </svg>
                    <span>Live session</span>
                </a>

                <a href="{{ url('/#question-bank') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-slate-500 hover:bg-slate-200/50 hover:text-[#0F172A] hover:translate-x-0.5 text-xs font-medium no-underline transition-all duration-200">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25"/>
                    </svg>
                    <span>Question bank</span>
                </a>

                <a href="{{ url('/profile') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-slate-500 hover:bg-slate-200/50 hover:text-[#0F172A] hover:translate-x-0.5 text-xs font-medium no-underline transition-all duration-200">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z"/>
                    </svg>
                    <span>Your recap</span>
                </a>
            </nav>
        </div>

        <!-- User Profile & Logout di Bawah Sidebar -->
        <div class="hidden lg:block pt-4 border-t border-slate-200/80 space-y-3">
            <div class="flex items-center gap-2.5">
                <div class="w-8 h-8 rounded-full bg-[#EAF2FF] text-[#1264D6] font-bold text-xs flex items-center justify-center uppercase shrink-0">
                    {{ substr(Auth::user()->first_name ?: Auth::user()->username, 0, 1) }}
                </div>
                <div class="min-w-0">
                    <p class="text-xs font-semibold text-[#0F172A] m-0 truncate">
                        {{ Auth::user()->first_name ?: Auth::user()->username }}
                    </p>
                    <p class="text-[10px] text-slate-400 m-0 truncate">
                        {{ Auth::user()->email }}
                    </p>
                </div>
            </div>
            <form action="{{ route('logout') }}" method="POST" class="m-0">
                @csrf
                <button type="submit" class="w-full flex items-center justify-center gap-2 py-2 rounded-xl bg-white hover:bg-red-50 text-slate-500 hover:text-red-600 border border-slate-200 hover:border-red-200 text-[11px] font-semibold cursor-pointer transition-all duration-200">
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9"/>
                    </svg>
                    <span>Log out</span>
                </button>
            </form>
        </div>
    </aside>

    <!-- ================= KONTEN UTAMA: CHOOSE AN INTERVIEW ================= -->
    <main class="flex-1 bg-white px-6 sm:px-10 lg:px-12 py-5 sm:py-6">
        <div class="max-w-4xl mx-auto">

            <!-- Top Bar: Practice studio & Step 1 of 2 -->
            <div class="animate-enter flex items-center justify-between gap-4 mb-3">
                <span class="text-xs font-medium text-slate-500">
                    Practice studio
                </span>
                <div class="flex items-center gap-2.5">
                    <span class="text-[11px] font-medium text-slate-400">Step 1 of 2</span>
                    <div class="flex items-center gap-1.5">
                        <span class="w-5 h-1 rounded-full bg-[#1264D6]"></span>
                        <span class="w-3 h-1 rounded-full bg-slate-200"></span>
                    </div>
                </div>
            </div>

            <!-- Heading & Subtitle -->
            <div class="animate-enter delay-1 pb-4 border-b border-slate-100">
                @if (session('status'))
                    <div role="status" class="mb-3 px-4 py-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs sm:text-sm font-medium">
                        {{ session('status') }}
                    </div>
                @endif
                <h1 class="text-2xl sm:text-[26px] font-bold text-[#0F172A] tracking-tight m-0">
                    Choose an interview
                </h1>
                <p class="text-xs sm:text-sm text-slate-500 mt-1 mb-0">
                    Choose the role you're applying for, then pick a test that matches your hiring round.
                </p>
            </div>

            <!-- Form Pemilihan Interview -->
            <form action="{{ url('/interview/start') }}" method="GET" class="mt-4 space-y-5">

                <!-- 1. Target Role -->
                <div class="animate-enter delay-2 space-y-3">
                    <h2 class="text-sm sm:text-base font-bold text-[#0F172A] m-0">
                        Target role
                    </h2>

                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        <!-- Dropdown Job Role -->
                        <div class="space-y-1.5">
                            <label for="job-role" class="block text-[11px] font-medium text-slate-500">
                                Job role
                            </label>
                            <div class="relative group">
                                <select
                                    id="job-role"
                                    name="role"
                                    onchange="renderInterviewTests()"
                                    class="w-full appearance-none rounded-xl border border-slate-200 hover:border-[#1264D6]/60 focus:border-[#1264D6] focus:ring-2 focus:ring-[#1264D6]/15 focus:outline-none bg-white px-4 py-2.5 pr-10 text-xs sm:text-sm font-semibold text-[#0F172A] cursor-pointer transition-all duration-200"
                                >
                                    <option value="software_engineer">Software Engineer</option>
                                    <option value="machine_learning">Machine Learning Engineer</option>
                                </select>
                                <svg class="w-4 h-4 text-slate-400 group-hover:text-[#1264D6] pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5"/>
                                </svg>
                            </div>
                        </div>

                        <!-- Dropdown Seniority -->
                        <div class="space-y-1.5">
                            <label for="seniority" class="block text-[11px] font-medium text-slate-500">
                                Seniority
                            </label>
                            <div class="relative group">
                                <select
                                    id="seniority"
                                    name="seniority"
                                    onchange="updateSummary(true)"
                                    class="w-full appearance-none rounded-xl border border-slate-200 hover:border-[#1264D6]/60 focus:border-[#1264D6] focus:ring-2 focus:ring-[#1264D6]/15 focus:outline-none bg-white px-4 py-2.5 pr-10 text-xs sm:text-sm font-semibold text-[#0F172A] cursor-pointer transition-all duration-200"
                                >
                                    <option value="Junior">Junior</option>
                                    <option value="Mid-level">Mid-level</option>
                                    <option value="Senior" selected>Senior</option>
                                </select>
                                <svg class="w-4 h-4 text-slate-400 group-hover:text-[#1264D6] pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                    <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5"/>
                                </svg>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- 2. Interview Tests -->
                <div class="animate-enter delay-3 space-y-3">
                    <div class="flex items-center justify-between gap-2">
                        <h2 class="text-sm sm:text-base font-bold text-[#0F172A] m-0">
                            Interview tests
                        </h2>
                        <span id="test-count-label" class="text-[11px] font-medium text-slate-400">
                            3 tests for Senior Software Engineer
                        </span>
                    </div>

                    <!-- Daftar Kartu Radio Interview Tests -->
                    <div id="test-list" class="rounded-2xl border border-slate-200 overflow-hidden divide-y divide-slate-200/80 bg-white shadow-[0_2px_10px_rgba(15,23,42,0.02)]">
                        <!-- Di-render dinamis oleh JS -->
                    </div>
                </div>

                <!-- 3. Bottom Summary & Continue Button -->
                <div class="animate-enter delay-4 pt-4 pb-2 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div id="summary-box">
                        <p id="summary-title" class="text-sm font-bold text-[#0F172A] m-0">
                            Behavioral interview
                        </p>
                        <p id="summary-meta" class="text-xs text-slate-400 mt-0.5 mb-0">
                            Senior Software Engineer · 30 min
                        </p>
                    </div>

                    <button
                        type="submit"
                        class="group inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] hover:shadow-[0_10px_22px_rgba(18,100,214,0.32)] active:scale-[0.98] text-white text-xs sm:text-sm font-semibold shadow-[0_6px_16px_rgba(18,100,214,0.24)] border-0 cursor-pointer transition-all duration-200"
                    >
                        <span>Continue to interview</span>
                        <span class="transition-transform duration-200 group-hover:translate-x-1">→</span>
                    </button>
                </div>

            </form>

        </div>
    </main>

    <script>
        const interviewTestsByRole = {
            software_engineer: {
                label: 'Software Engineer',
                tests: [
                    {
                        id: 'behavioral',
                        title: 'Behavioral interview',
                        desc: 'Use examples from past projects to show how you lead, collaborate, and handle trade-offs.',
                        duration: '30 min'
                    },
                    {
                        id: 'system_design',
                        title: 'System design',
                        desc: 'Architect scalable APIs, databases, and backend services under real-world constraints.',
                        duration: '45 min'
                    },
                    {
                        id: 'coding_algorithms',
                        title: 'Coding & algorithms',
                        desc: 'Work through data structures, problem-solving, and clean code trade-offs aloud.',
                        duration: '45 min'
                    }
                ]
            },
            machine_learning: {
                label: 'Machine Learning Engineer',
                tests: [
                    {
                        id: 'behavioral',
                        title: 'Behavioral interview',
                        desc: 'Use examples from past ML projects to show how you collaborate and handle trade-offs.',
                        duration: '30 min'
                    },
                    {
                        id: 'ml_system_design',
                        title: 'ML system design',
                        desc: 'Design end-to-end training pipelines, feature stores, and model serving at scale.',
                        duration: '45 min'
                    },
                    {
                        id: 'model_deep_dive',
                        title: 'Model & math deep-dive',
                        desc: 'Explain loss functions, evaluation metrics, overfitting, and optimization choices.',
                        duration: '45 min'
                    }
                ]
            }
        };

        let selectedTestIndex = 0;

        function renderInterviewTests() {
            const roleKey = document.getElementById('job-role').value;
            const roleData = interviewTestsByRole[roleKey];
            const container = document.getElementById('test-list');

            selectedTestIndex = 0;

            container.innerHTML = roleData.tests.map((test, idx) => {
                const isSelected = idx === selectedTestIndex;
                return `
                    <label
                        onclick="selectTest(${idx})"
                        style="animation-delay: ${idx * 65}ms"
                        class="test-card animate-enter first:rounded-t-[15px] last:rounded-b-[15px] flex items-center justify-between gap-4 px-5 py-3.5 cursor-pointer transition-all duration-200 ${isSelected ? 'bg-[#F0F6FF] ring-1 ring-inset ring-[#1264D6]/70' : 'bg-white hover:bg-slate-50/90'}"
                    >
                        <div class="flex items-center gap-4">
                            <input
                                type="radio"
                                name="test_type"
                                value="${test.id}"
                                ${isSelected ? 'checked' : ''}
                                class="sr-only"
                            >
                            <!-- Custom Radio Circle -->
                            <span class="radio-dot w-[18px] h-[18px] rounded-full border-[1.8px] border-solid flex items-center justify-center shrink-0 transition-colors duration-200 ${isSelected ? 'border-[#1264D6] bg-white' : 'border-slate-300 bg-white'}">
                                <span class="radio-inner w-2.5 h-2.5 rounded-full bg-[#1264D6] ${isSelected ? 'scale-100 opacity-100' : 'scale-0 opacity-0'}"></span>
                            </span>

                            <div>
                                <p class="text-xs sm:text-sm font-bold text-[#0F172A] m-0 leading-snug">
                                    ${test.title}
                                </p>
                                <p class="text-xs text-slate-500 mt-1 mb-0 leading-relaxed">
                                    ${test.desc}
                                </p>
                            </div>
                        </div>

                        <div class="flex items-center gap-1.5 text-slate-400 text-[11px] font-medium shrink-0">
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z"/>
                            </svg>
                            <span>${test.duration}</span>
                        </div>
                    </label>
                `;
            }).join('');

            updateSummary(true);
        }

        function selectTest(idx) {
            if (selectedTestIndex === idx) return;
            selectedTestIndex = idx;
            const cards = document.querySelectorAll('.test-card');

            cards.forEach((card, i) => {
                const isSelected = i === idx;
                const radio = card.querySelector('input[type="radio"]');
                const dotOuter = card.querySelector('.radio-dot');
                const dotInner = dotOuter.querySelector('.radio-inner');

                radio.checked = isSelected;

                if (isSelected) {
                    card.className = 'test-card first:rounded-t-[15px] last:rounded-b-[15px] flex items-center justify-between gap-4 px-5 py-3.5 cursor-pointer transition-all duration-200 bg-[#F0F6FF] ring-1 ring-inset ring-[#1264D6]/70';
                    dotOuter.classList.remove('border-slate-300');
                    dotOuter.classList.add('border-[#1264D6]');
                    dotInner.classList.remove('scale-0', 'opacity-0');
                    dotInner.classList.add('scale-100', 'opacity-100');
                } else {
                    card.className = 'test-card first:rounded-t-[15px] last:rounded-b-[15px] flex items-center justify-between gap-4 px-5 py-3.5 cursor-pointer transition-all duration-200 bg-white hover:bg-slate-50/90';
                    dotOuter.classList.remove('border-[#1264D6]');
                    dotOuter.classList.add('border-slate-300');
                    dotInner.classList.remove('scale-100', 'opacity-100');
                    dotInner.classList.add('scale-0', 'opacity-0');
                }
            });

            updateSummary(true);
        }

        function updateSummary(animate = false) {
            const roleKey = document.getElementById('job-role').value;
            const seniority = document.getElementById('seniority').value;
            const roleData = interviewTestsByRole[roleKey];
            const activeTest = roleData.tests[selectedTestIndex];

            document.getElementById('test-count-label').textContent =
                `${roleData.tests.length} tests for ${seniority} ${roleData.label}`;
            document.getElementById('summary-title').textContent = activeTest.title;
            document.getElementById('summary-meta').textContent =
                `${seniority} ${roleData.label} · ${activeTest.duration}`;

            if (animate) {
                const box = document.getElementById('summary-box');
                box.classList.remove('animate-summary');
                void box.offsetWidth;
                box.classList.add('animate-summary');
            }
        }

        document.addEventListener('DOMContentLoaded', renderInterviewTests);
    </script>
</body>
</html>