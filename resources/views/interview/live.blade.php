<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <meta name="description" content="Live Session - Practice Studio | Cakap">
    <title>Live Session | Cakap</title>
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
        *, *::before, *::after {
            box-sizing: border-box;
            border: 0 solid #e2e8f0;
            font-family: 'Poppins', sans-serif !important;
        }
        html, body, button {
            font-family: 'Poppins', sans-serif !important;
        }
        html, body {
            height: auto !important;
            min-height: 100%;
        }

        /* Animasi masuk halaman */
        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(12px); }
            to   { opacity: 1; transform: translateY(0); }
        }
        .animate-enter {
            opacity: 0;
            animation: fadeUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) forwards;
        }
        .delay-1 { animation-delay: 80ms; }
        .delay-2 { animation-delay: 160ms; }

        /* Animasi gelombang suara AI saat berbicara */
        @keyframes waveBounce {
            0%, 100% { height: 6px; }
            50%      { height: 22px; }
        }
        .ai-speaking .wave-bar {
            animation: waveBounce 0.75s ease-in-out infinite;
        }
        .ai-speaking .wave-bar:nth-child(2) { animation-delay: 0.12s; }
        .ai-speaking .wave-bar:nth-child(3) { animation-delay: 0.24s; }
        .ai-speaking .wave-bar:nth-child(4) { animation-delay: 0.16s; }
        .ai-speaking .wave-bar:nth-child(5) { animation-delay: 0.08s; }

        /* Transisi ganti teks pertanyaan */
        @keyframes questionSwap {
            from { opacity: 0; transform: translateY(6px); }
            to   { opacity: 1; transform: translateY(0); }
        }
        .animate-question {
            animation: questionSwap 0.3s ease-out forwards;
        }
    </style>
</head>
<body class="bg-white text-[#0F172A] m-0 p-0 antialiased min-h-screen flex flex-col lg:flex-row">

    @php
        $roleKey = $roleKey ?? request('role', 'software_engineer');
        $seniority = $seniority ?? request('seniority', 'Senior');
        $testType = $testType ?? request('test_type', 'behavioral');

        $roleLabels = \App\Services\InterviewEvaluatorService::ROLES;
        $testTypesMeta = \App\Services\InterviewEvaluatorService::TEST_TYPES;

        $roleLabel = $roleLabels[$roleKey] ?? 'Software Engineer';
        $testTitle = $testTypesMeta[$testType]['title'] ?? 'Behavioral interview';
        $testDuration = $testTypesMeta[$testType]['duration'] ?? '30 min';
        $userName = trim((Auth::user()->first_name ?? '') . ' ' . (Auth::user()->last_name ?? '')) ?: (Auth::user()->username ?? 'Candidate');
    @endphp

    <!-- ================= SIDEBAR KIRI ================= -->
    <aside class="w-full lg:w-[240px] shrink-0 bg-[#F8FAFC] border-b lg:border-b-0 lg:border-r border-slate-200/80 flex flex-col justify-between p-5 lg:sticky lg:top-0 lg:h-screen">
        <div>
            <div class="pb-5 border-b border-slate-200/80">
                <a href="{{ url('/') }}" class="inline-flex items-center no-underline group">
                    <img src="{{ asset('img/logo.png') }}" alt="Cakap" class="h-7 w-auto object-contain transition-transform duration-200 group-hover:scale-105">
                </a>
                <p class="text-[11px] text-slate-400 mt-1.5 mb-0">
                    A place to practice.
                </p>
            </div>

            <nav class="mt-5 space-y-1.5">
                <a href="{{ route('dashboard') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-[#EAF2FF] text-[#1264D6] text-xs font-semibold no-underline transition-all">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-9a2.25 2.25 0 00-2.25-2.25h-9A2.25 2.25 0 002.25 7.5v9a2.25 2.25 0 002.25 2.25z"/>
                    </svg>
                    <span>Live session</span>
                </a>

                <a href="{{ url('/#question-bank') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-slate-500 hover:bg-slate-200/50 hover:text-[#0F172A] text-xs font-medium no-underline transition-all">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25"/>
                    </svg>
                    <span>Question bank</span>
                </a>

                <a href="{{ url('/profile') }}" class="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-slate-500 hover:bg-slate-200/50 hover:text-[#0F172A] text-xs font-medium no-underline transition-all">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" stroke-width="1.9" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z"/>
                    </svg>
                    <span>Your recap</span>
                </a>
            </nav>
        </div>

        <!-- User Profile di Bawah Sidebar -->
        <div class="hidden lg:block pt-4 border-t border-slate-200/80 space-y-3">
            <div class="flex items-center gap-2.5">
                <div class="w-8 h-8 rounded-full bg-[#EAF2FF] text-[#1264D6] font-bold text-xs flex items-center justify-center uppercase shrink-0">
                    {{ substr($userName, 0, 1) }}
                </div>
                <div class="min-w-0">
                    <p class="text-xs font-semibold text-[#0F172A] m-0 truncate">{{ $userName }}</p>
                    <p class="text-[10px] text-slate-400 m-0 truncate">{{ Auth::user()->email }}</p>
                </div>
            </div>
            <form action="{{ route('logout') }}" method="POST" class="m-0">
                @csrf
                <button type="submit" class="w-full flex items-center justify-center gap-2 py-2 rounded-xl bg-white hover:bg-red-50 text-slate-500 hover:text-red-600 border border-slate-200 hover:border-red-200 text-[11px] font-semibold cursor-pointer transition-all">
                    <span>Log out</span>
                </button>
            </form>
        </div>
    </aside>

    <!-- ================= KONTEN UTAMA: LIVE SESSION ================= -->
    <main class="flex-1 bg-white px-5 sm:px-10 lg:px-12 py-5 sm:py-6 flex flex-col justify-between min-h-screen">
        <div class="max-w-5xl w-full mx-auto space-y-5">

            <!-- Header Bar -->
            <div class="animate-enter flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                    <span class="text-xs font-medium text-slate-400">Practice studio</span>
                    <h1 class="text-2xl sm:text-[28px] font-bold text-[#0F172A] tracking-tight mt-0.5 mb-1">
                        Live session
                    </h1>
                    <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                        <span>{{ $testTitle }}</span>
                        <span class="text-slate-300">|</span>
                        <span class="font-medium text-[#0F172A]">{{ $roleLabel }} / {{ $seniority }}</span>
                        <span class="inline-flex items-center gap-1 text-slate-400">
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z"/>
                            </svg>
                            <span id="session-timer">00:00</span> / {{ $testDuration }}
                        </span>
                    </div>
                </div>

                <button
                    id="btn-finish-top"
                    type="button"
                    onclick="finishSession()"
                    class="self-start sm:self-center inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold shadow-[0_6px_16px_rgba(18,100,214,0.25)] border-0 cursor-pointer transition-all active:scale-[0.98]"
                >
                    <span>Finish session</span>
                    <span>→</span>
                </button>
            </div>

            <!-- ================= STAGE KAMERA LAPTOP + OVERLAY ================= -->
            <div id="video-stage" class="animate-enter delay-1 relative w-full h-[320px] sm:h-[380px] lg:h-[400px] xl:h-[430px] rounded-[20px] bg-[#0B1120] overflow-hidden shadow-[0_18px_40px_rgba(15,23,42,0.16)] select-none">

                <!-- Live Video Stream dari Kamera Laptop (Mirror) -->
                <video
                    id="webcam-video"
                    autoplay
                    playsinline
                    muted
                    class="w-full h-full object-cover -scale-x-100 transition-opacity duration-300"
                ></video>

                <!-- Fallback Layar saat Kamera Dimatikan / Belum Diizinkan -->
                <div id="camera-fallback" class="hidden absolute inset-0 bg-gradient-to-br from-[#0F172A] via-[#1E293B] to-[#0B1120] flex flex-col items-center justify-center text-center p-6">
                    <div class="w-16 h-16 rounded-full bg-white/10 text-white font-bold text-xl flex items-center justify-center mb-3 border border-white/15 uppercase">
                        {{ substr($userName, 0, 1) }}
                    </div>
                    <p id="camera-fallback-text" class="text-sm font-semibold text-white m-0">Camera is off</p>
                    <p class="text-xs text-slate-400 mt-1 mb-4 max-w-xs">
                        Aktifkan kamera laptop untuk melatih ekspresi dan kontak mata selama simulasi.
                    </p>
                    <button
                        type="button"
                        onclick="initCamera()"
                        class="px-4 py-2 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold border-0 cursor-pointer transition-colors"
                    >
                        Enable camera
                    </button>
                </div>

                <!-- Gradient halus atas & bawah agar overlay selalu terbaca -->
                <div class="pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b from-black/50 to-transparent"></div>
                <div class="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-black/75 via-black/30 to-transparent"></div>

                <!-- Overlay Kiri Atas: LIVE INTERVIEW -->
                <div class="absolute top-4 left-4 z-10 inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-black/45 backdrop-blur-md border border-white/15">
                    <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
                    <span class="text-[10px] font-semibold tracking-wider uppercase text-white/90">
                        LIVE INTERVIEW &nbsp;/&nbsp; {{ strtoupper($roleLabel) }}
                    </span>
                </div>

                <!-- Overlay Kanan Atas: Studio View (Fullscreen Toggle) -->
                <button
                    type="button"
                    onclick="toggleFullscreen()"
                    class="absolute top-4 right-4 z-10 inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-black/45 hover:bg-black/65 backdrop-blur-md border border-white/15 text-[10px] font-medium text-white cursor-pointer transition-colors"
                >
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 3.75v4.5m0-4.5h4.5m-4.5 0L9 9M3.75 20.25v-4.5m0 4.5h4.5m-4.5 0L9 15M20.25 3.75h-4.5m4.5 0v4.5m0-4.5L15 9m5.25 11.25h-4.5m4.5 0v-4.5m0 4.5L15 15"/>
                    </svg>
                    <span>Studio view</span>
                </button>

                <!-- Overlay Kiri Bawah: Nama User + Status Kamera -->
                <div class="absolute bottom-5 left-5 z-10 hidden sm:block">
                    <p class="text-xs font-semibold text-white m-0 drop-shadow">{{ $userName }}</p>
                    <p id="cam-status-label" class="text-[10px] text-white/75 m-0">You · Camera on</p>
                </div>

                <!-- Overlay Tengah Bawah: Live Caption Box + Control Bar -->
                <div class="absolute bottom-4 left-1/2 -translate-x-1/2 z-20 flex flex-col items-center gap-2.5 w-[92%] sm:w-auto">
                    
                    <!-- Kotak Live Subtitle / Transkrip -->
                    <div id="caption-box" class="w-full sm:w-[390px] px-4 py-2.5 rounded-xl bg-black/55 backdrop-blur-md border border-white/10 text-left transition-all duration-200">
                        <div class="flex items-start gap-2.5">
                            <span class="text-[9px] font-bold tracking-wider uppercase text-blue-300 mt-0.5 shrink-0">YOU</span>
                            <p id="live-transcript" class="text-[11px] text-white/90 m-0 leading-relaxed line-clamp-2">
                                Speak naturally to answer Satria's question...
                            </p>
                        </div>
                    </div>

                    <!-- Floating Control Pill -->
                    <div class="inline-flex items-center gap-1.5 sm:gap-2 px-2.5 py-1.5 rounded-full bg-white/95 backdrop-blur-md shadow-[0_10px_28px_rgba(0,0,0,0.28)] border border-white/60">
                        
                        <!-- Toggle Mic -->
                        <button
                            id="btn-mic"
                            type="button"
                            onclick="toggleMic()"
                            title="Mute / Unmute Mic"
                            class="w-9 h-9 rounded-full bg-[#EFF6FF] text-[#1264D6] hover:bg-blue-100 flex items-center justify-center border-0 cursor-pointer transition-colors"
                        >
                            <svg id="icon-mic-on" class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M12 18.75a6 6 0 006-6v-1.5m-6 7.5a6 6 0 01-6-6v-1.5m6 7.5v3.75m-3.75 0h7.5M12 15.75a3 3 0 01-3-3V4.5a3 3 0 116 0v8.25a3 3 0 01-3 3z"/>
                            </svg>
                            <svg id="icon-mic-off" class="w-4 h-4 hidden" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M19 19L5 5m7 13.75a6 6 0 01-6-6v-1.5m6 7.5v3.75m-3.75 0h7.5M12 15.75a3 3 0 01-3-3V9m3-4.5a3 3 0 013 3v3.5"/>
                            </svg>
                        </button>

                        <!-- Toggle Camera -->
                        <button
                            id="btn-cam"
                            type="button"
                            onclick="toggleCamera()"
                            title="Turn Camera On / Off"
                            class="w-9 h-9 rounded-full bg-[#EFF6FF] text-[#1264D6] hover:bg-blue-100 flex items-center justify-center border-0 cursor-pointer transition-colors"
                        >
                            <svg id="icon-cam-on" class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-9a2.25 2.25 0 00-2.25-2.25h-9A2.25 2.25 0 002.25 7.5v9a2.25 2.25 0 002.25 2.25z"/>
                            </svg>
                            <svg id="icon-cam-off" class="w-4 h-4 hidden" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M3 3l18 18M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-1.2M4.5 5.25h1.5m4.5 0h3a2.25 2.25 0 012.25 2.25v3"/>
                            </svg>
                        </button>

                        <!-- Toggle Captions (CC) -->
                        <button
                            id="btn-cc"
                            type="button"
                            onclick="toggleCaptions()"
                            title="Toggle Live Captions"
                            class="w-9 h-9 rounded-full bg-slate-100 text-[#0F172A] hover:bg-slate-200 flex items-center justify-center text-[10px] font-bold border-0 cursor-pointer transition-colors"
                        >
                            CC
                        </button>

                        <!-- Replay Suara Pertanyaan AI -->
                        <button
                            type="button"
                            onclick="speakCurrentQuestion()"
                            title="Ulangi suara pertanyaan AI"
                            class="w-9 h-9 rounded-full bg-slate-100 text-slate-600 hover:bg-[#EFF6FF] hover:text-[#1264D6] flex items-center justify-center border-0 cursor-pointer transition-colors"
                        >
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M19.114 5.636a9 9 0 010 12.728M16.463 8.288a5.25 5.25 0 010 7.424M6.75 8.25l4.72-4.72a.75.75 0 011.28.53v15.88a.75.75 0 01-1.28.53l-4.72-4.72H4.51c-.88 0-1.704-.507-1.938-1.354A9.01 9.01 0 012.25 12c0-.83.112-1.633.322-2.396C2.806 8.756 3.63 8.25 4.51 8.25H6.75z"/>
                            </svg>
                        </button>

                        <span class="h-5 w-[1px] bg-slate-200 mx-0.5"></span>

                        <!-- Tombol End -->
                        <button
                            type="button"
                            onclick="finishSession()"
                            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-red-50 hover:bg-red-500 text-red-600 hover:text-white text-xs font-semibold border-0 cursor-pointer transition-colors"
                        >
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 3.75L18 6m0 0l2.25 2.25M18 6l2.25-2.25M18 6l-2.25 2.25m1.5 13.5c-8.284 0-15-6.716-15-15V4.5A2.25 2.25 0 014.5 2.25h1.372c.516 0 .966.351 1.091.852l1.106 4.423c.11.44-.054.902-.417 1.173l-1.293.97a1.062 1.062 0 00-.38 1.21 12.035 12.035 0 007.143 7.143c.441.162.928-.004 1.21-.38l.97-1.293a1.125 1.125 0 011.173-.417l4.423 1.106c.5.125.852.575.852 1.091V19.5a2.25 2.25 0 01-2.25 2.25h-2.25z"/>
                            </svg>
                            <span>End</span>
                        </button>
                    </div>
                </div>

                <!-- Overlay Kanan Bawah: Kartu AI Interviewer (Satria) -->
                <div id="ai-card" class="hidden md:flex flex-col items-center justify-center absolute bottom-4 right-4 z-20 w-[148px] bg-white/95 backdrop-blur-md rounded-2xl p-4 shadow-[0_14px_30px_rgba(0,0,0,0.25)] border border-white text-center">
                    <div class="w-12 h-12 rounded-full bg-[#EAF2FF] flex items-center justify-center gap-1 mb-2.5">
                        <span class="wave-bar w-1 h-2.5 rounded-full bg-[#1264D6] transition-all"></span>
                        <span class="wave-bar w-1 h-4 rounded-full bg-[#1264D6] transition-all"></span>
                        <span class="wave-bar w-1 h-5 rounded-full bg-[#1264D6] transition-all"></span>
                        <span class="wave-bar w-1 h-3.5 rounded-full bg-[#1264D6] transition-all"></span>
                        <span class="wave-bar w-1 h-2 rounded-full bg-[#1264D6] transition-all"></span>
                    </div>
                    <p class="text-xs font-bold text-[#0F172A] m-0">Satria</p>
                    <p class="text-[10px] text-slate-400 m-0">Your AI Interviewer</p>
                    <div class="mt-2.5 inline-flex items-center gap-1.5">
                        <span id="ai-status-dot" class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                        <span id="ai-status-text" class="text-[9px] font-bold tracking-wider uppercase text-slate-500">
                            LISTENING
                        </span>
                    </div>
                </div>

            </div>

            <!-- ================= KARTU PERTANYAAN + SAVE & NEXT ================= -->
            <div class="animate-enter delay-2 rounded-2xl bg-white border border-slate-200/90 p-5 sm:p-6 shadow-[0_4px_16px_rgba(15,23,42,0.03)] space-y-4">
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-5">
                    <div class="space-y-2.5 flex-1">
                        <!-- Indikator Nomor, Kategori & Toggle Auto-Next -->
                        <div class="flex flex-wrap items-center gap-2.5">
                            <span id="q-counter" class="text-xs font-bold text-[#1264D6]">01 / 05</span>
                            <span id="q-category" class="text-xs font-medium text-slate-400">Loading...</span>
                            <button
                                id="btn-auto-next"
                                type="button"
                                onclick="toggleAutoNext()"
                                aria-pressed="false"
                                title="Otomatis lanjut ke pertanyaan berikutnya saat selesai bicara"
                                class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200/80 text-slate-600 text-[11px] font-semibold border-0 cursor-pointer transition-colors"
                            >
                                <span id="auto-next-dot" class="w-1.5 h-1.5 rounded-full bg-slate-400"></span>
                                <span id="auto-next-label">Auto-next: Off</span>
                            </button>
                            <span id="auto-next-countdown" class="hidden inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EFF6FF] text-[#1264D6] text-[11px] font-semibold">
                                <span id="auto-next-countdown-text">Next in 3s...</span>
                                <button type="button" onclick="cancelAutoNext()" class="text-[#1264D6] hover:underline bg-transparent border-0 p-0 text-[11px] font-bold cursor-pointer">Cancel</button>
                            </span>
                            <span id="save-status" class="text-[11px] font-medium text-emerald-600 hidden"></span>
                        </div>

                        <!-- Navigable Question Pills (1..5) -->
                        <div id="q-progress-bars" class="flex flex-wrap items-center gap-1.5">
                            <!-- Di-render via JS -->
                        </div>

                        <!-- Teks Pertanyaan -->
                        <h2 id="q-text" class="text-sm sm:text-base font-bold text-[#0F172A] m-0 leading-snug pt-0.5">
                            Preparing your interview question...
                        </h2>
                    </div>

                    <!-- Tombol Aksi Pertanyaan -->
                    <div class="flex flex-wrap items-center gap-2 shrink-0 self-end sm:self-center">
                        <button
                            type="button"
                            onclick="toggleManualInput()"
                            id="btn-type-toggle"
                            class="px-3 py-2.5 rounded-xl bg-slate-50 hover:bg-[#EFF6FF] text-slate-600 hover:text-[#1264D6] border border-slate-200 text-xs font-semibold cursor-pointer transition-colors"
                        >
                            Type answer
                        </button>
                        <button
                            type="button"
                            onclick="speakCurrentQuestion()"
                            class="px-3 py-2.5 rounded-xl bg-slate-50 hover:bg-[#EFF6FF] text-slate-600 hover:text-[#1264D6] border border-slate-200 text-xs font-semibold cursor-pointer transition-colors"
                        >
                            Replay voice
                        </button>
                        <button
                            id="btn-prev-q"
                            type="button"
                            onclick="prevQuestion()"
                            disabled
                            class="inline-flex items-center gap-1 px-3.5 py-2.5 rounded-xl bg-slate-50 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed text-slate-700 border border-slate-200 text-xs font-semibold cursor-pointer transition-colors"
                        >
                            <span>←</span>
                            <span>Prev</span>
                        </button>
                        <button
                            id="btn-next-q"
                            type="button"
                            onclick="nextQuestion()"
                            class="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0B4FB0] text-white text-xs font-semibold shadow-sm border-0 cursor-pointer transition-all active:scale-[0.98]"
                        >
                            <span>Next</span>
                            <span>→</span>
                        </button>
                    </div>
                </div>

                <!-- Optional Text Answer Fallback (untuk browser tanpa SpeechRecognition / tanpa mic) -->
                <div id="manual-answer-box" class="hidden pt-3 border-t border-slate-100 space-y-2">
                    <label for="manual-answer-input" class="block text-[11px] font-medium text-slate-500">
                        Typed answer (combined with or replaces voice transcript when saving)
                    </label>
                    <textarea
                        id="manual-answer-input"
                        rows="3"
                        placeholder="Type your answer using Situation, Task, Action, and Result..."
                        class="w-full rounded-xl border border-slate-200 focus:border-[#1264D6] focus:outline-none p-3 text-xs text-[#0F172A] resize-y"
                    ></textarea>
                </div>

                <!-- Last Saved Evaluation Banner (muncul setelah menjawab pertanyaan) -->
                <div id="eval-feedback-banner" class="hidden rounded-xl bg-[#F4F7FB] border border-slate-200/80 p-3.5 text-xs space-y-1">
                    <div class="flex items-center justify-between gap-2">
                        <span class="font-bold text-[#0F172A]">Previous question feedback</span>
                        <span id="eval-score-badge" class="font-bold text-[#1264D6]"></span>
                    </div>
                    <p id="eval-feedback-text" class="text-slate-600 m-0"></p>
                    <p id="eval-try-next" class="text-amber-700 font-medium m-0"></p>
                </div>
            </div>

        </div>

        <!-- ================= FOOTER BAR PRIVACY ================= -->
        <footer class="max-w-5xl w-full mx-auto mt-6 pt-4 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-slate-400">
            <div class="inline-flex items-center gap-1.5">
                <svg class="w-3.5 h-3.5 text-[#1264D6]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75m-.75 11.25h10.5a2.25 2.25 0 002.25-2.25v-6.75a2.25 2.25 0 00-2.25-2.25H6.75a2.25 2.25 0 00-2.25 2.25v6.75a2.25 2.25 0 002.25 2.25z"/>
                </svg>
                <span>Your space to practice. Encrypted and private.</span>
            </div>
            <div class="flex items-center gap-4">
                <span>Session #{{ str_pad((string) ($session->id ?? 1), 3, '0', STR_PAD_LEFT) }}</span>
                <span class="inline-flex items-center gap-1.5 text-slate-500">
                    <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                    Connection excellent
                </span>
            </div>
        </footer>
    </main>

    <script>
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
        const sessionId = {{ (int) ($session->id ?? 0) }};
        const storeAnswerUrl = "{{ isset($session) ? route('interview.answers.store', $session) : '' }}";
        const finishSessionUrl = "{{ isset($session) ? route('interview.finish', $session) : '' }}";
        const dashboardUrl = "{{ route('dashboard') }}";

        const sessionQuestions = @json($questions ?? []);
        const questionDrafts = sessionQuestions.map(() => ({
            spoken: '',
            typed: '',
            saved: false,
            evaluation: null,
        }));
        let currentIndex = 0;
        let finalTranscript = '';
        let interimTranscript = '';
        let questionStartTime = 0;
        let isSubmitting = false;
        let isAiSpeaking = false;
        let isAutoNextEnabled = false;
        let silenceTimeoutId = null;
        let countdownIntervalId = null;

        // ================= WEBCAM & MICROPHONE =================
        let mediaStream = null;
        let isMicOn = true;
        let isCamOn = true;
        let showCaptions = true;
        let recognition = null;

        async function initCamera() {
            const video = document.getElementById('webcam-video');
            const fallback = document.getElementById('camera-fallback');
            const statusLabel = document.getElementById('cam-status-label');

            try {
                if (mediaStream) {
                    mediaStream.getTracks().forEach(t => t.stop());
                }
                mediaStream = await navigator.mediaDevices.getUserMedia({
                    video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
                    audio: true
                });
                video.srcObject = mediaStream;
                video.classList.remove('opacity-0');
                fallback.classList.add('hidden');
                isCamOn = true;
                statusLabel.textContent = 'You · Camera on';
                initSpeechRecognition();
            } catch (err) {
                video.classList.add('opacity-0');
                fallback.classList.remove('hidden');
                document.getElementById('camera-fallback-text').textContent = 'Camera access needed';
                statusLabel.textContent = 'You · Camera off';
                isCamOn = false;
            }
        }

        function toggleCamera() {
            if (!mediaStream) {
                initCamera();
                return;
            }
            const videoTrack = mediaStream.getVideoTracks()[0];
            if (!videoTrack) return;

            isCamOn = !isCamOn;
            videoTrack.enabled = isCamOn;

            document.getElementById('webcam-video').classList.toggle('opacity-0', !isCamOn);
            document.getElementById('camera-fallback').classList.toggle('hidden', isCamOn);
            document.getElementById('icon-cam-on').classList.toggle('hidden', !isCamOn);
            document.getElementById('icon-cam-off').classList.toggle('hidden', isCamOn);
            document.getElementById('cam-status-label').textContent = isCamOn ? 'You · Camera on' : 'You · Camera off';

            const btn = document.getElementById('btn-cam');
            btn.className = isCamOn
                ? 'w-9 h-9 rounded-full bg-[#EFF6FF] text-[#1264D6] hover:bg-blue-100 flex items-center justify-center border-0 cursor-pointer transition-colors'
                : 'w-9 h-9 rounded-full bg-red-50 text-red-600 hover:bg-red-100 flex items-center justify-center border-0 cursor-pointer transition-colors';
        }

        function toggleMic() {
            isMicOn = !isMicOn;
            if (mediaStream) {
                mediaStream.getAudioTracks().forEach(track => track.enabled = isMicOn);
            }

            document.getElementById('icon-mic-on').classList.toggle('hidden', !isMicOn);
            document.getElementById('icon-mic-off').classList.toggle('hidden', isMicOn);

            const btn = document.getElementById('btn-mic');
            btn.className = isMicOn
                ? 'w-9 h-9 rounded-full bg-[#EFF6FF] text-[#1264D6] hover:bg-blue-100 flex items-center justify-center border-0 cursor-pointer transition-colors'
                : 'w-9 h-9 rounded-full bg-red-50 text-red-600 hover:bg-red-100 flex items-center justify-center border-0 cursor-pointer transition-colors';

            if (recognition) {
                if (isMicOn) {
                    try { recognition.start(); } catch (e) {}
                } else {
                    try { recognition.stop(); } catch (e) {}
                }
            }
        }

        function toggleCaptions() {
            showCaptions = !showCaptions;
            document.getElementById('caption-box').classList.toggle('hidden', !showCaptions);
            const btn = document.getElementById('btn-cc');
            btn.className = showCaptions
                ? 'w-9 h-9 rounded-full bg-slate-100 text-[#0F172A] hover:bg-slate-200 flex items-center justify-center text-[10px] font-bold border-0 cursor-pointer transition-colors'
                : 'w-9 h-9 rounded-full bg-transparent text-slate-400 hover:bg-slate-100 flex items-center justify-center text-[10px] font-bold border-0 cursor-pointer transition-colors';
        }

        function toggleFullscreen() {
            const stage = document.getElementById('video-stage');
            if (!document.fullscreenElement) {
                stage.requestFullscreen?.();
            } else {
                document.exitFullscreen?.();
            }
        }

        // ================= AI VOICE (JS TEXT-TO-SPEECH) =================
        function setAiState(speaking) {
            isAiSpeaking = speaking;
            const card = document.getElementById('ai-card');
            const dot = document.getElementById('ai-status-dot');
            const text = document.getElementById('ai-status-text');

            if (speaking) {
                cancelAutoNext();
                card.classList.add('ai-speaking');
                dot.className = 'w-1.5 h-1.5 rounded-full bg-[#1264D6] animate-ping';
                text.textContent = 'SPEAKING';
                text.className = 'text-[9px] font-bold tracking-wider uppercase text-[#1264D6]';
            } else {
                card.classList.remove('ai-speaking');
                dot.className = 'w-1.5 h-1.5 rounded-full bg-emerald-500';
                text.textContent = 'LISTENING';
                text.className = 'text-[9px] font-bold tracking-wider uppercase text-slate-500';
            }
        }

        function speakText(text) {
            if (!('speechSynthesis' in window)) return;

            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = 'en-US';
            utterance.rate = 0.96;
            utterance.pitch = 1.0;

            // Pilih suara bahasa Inggris yang paling natural jika tersedia
            const voices = window.speechSynthesis.getVoices();
            const preferred = voices.find(v => /en-(US|GB)/i.test(v.lang) && /(Google|Natural|Aria|Guy|Samantha)/i.test(v.name))
                           || voices.find(v => /en/i.test(v.lang));
            if (preferred) utterance.voice = preferred;

            utterance.onstart = () => setAiState(true);
            utterance.onend = () => setAiState(false);
            utterance.onerror = () => setAiState(false);

            window.speechSynthesis.speak(utterance);
        }

        function speakCurrentQuestion() {
            const q = sessionQuestions[currentIndex];
            if (q) speakText(q.text);
        }

        // ================= LIVE TRANSCRIPT (WEB SPEECH RECOGNITION) =================
        function initSpeechRecognition() {
            const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
            if (!SpeechRec || recognition) return;

            recognition = new SpeechRec();
            recognition.continuous = true;
            recognition.interimResults = true;
            recognition.lang = 'en-US';

            recognition.onresult = (event) => {
                let latestFinal = '';
                let latestInterim = '';
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    const text = event.results[i][0].transcript;
                    if (event.results[i].isFinal) {
                        latestFinal += text + ' ';
                    } else {
                        latestInterim += text + ' ';
                    }
                }
                if (latestFinal) {
                    finalTranscript = (finalTranscript + ' ' + latestFinal).trim();
                }
                interimTranscript = latestInterim.trim();
                const display = [finalTranscript, interimTranscript].filter(Boolean).join(' ').trim();
                if (display) {
                    document.getElementById('live-transcript').textContent = display;
                    scheduleAutoNext(display);
                }
            };

            recognition.onend = () => {
                if (isMicOn && mediaStream) {
                    try { recognition.start(); } catch (e) {}
                }
            };

            try { recognition.start(); } catch (e) {}
        }

        // ================= AUTO-NEXT & NAVIGASI HYBRID =================
        function toggleAutoNext() {
            isAutoNextEnabled = !isAutoNextEnabled;
            const btn = document.getElementById('btn-auto-next');
            const dot = document.getElementById('auto-next-dot');
            const label = document.getElementById('auto-next-label');

            btn.setAttribute('aria-pressed', isAutoNextEnabled ? 'true' : 'false');
            if (isAutoNextEnabled) {
                btn.className = 'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EFF6FF] hover:bg-blue-100 text-[#1264D6] text-[11px] font-semibold border-0 cursor-pointer transition-colors';
                dot.className = 'w-1.5 h-1.5 rounded-full bg-[#1264D6]';
                label.textContent = 'Auto-next: On';
            } else {
                btn.className = 'inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200/80 text-slate-600 text-[11px] font-semibold border-0 cursor-pointer transition-colors';
                dot.className = 'w-1.5 h-1.5 rounded-full bg-slate-400';
                label.textContent = 'Auto-next: Off';
                cancelAutoNext();
            }
        }

        function cancelAutoNext() {
            if (silenceTimeoutId) {
                clearTimeout(silenceTimeoutId);
                silenceTimeoutId = null;
            }
            if (countdownIntervalId) {
                clearInterval(countdownIntervalId);
                countdownIntervalId = null;
            }
            document.getElementById('auto-next-countdown')?.classList.add('hidden');
        }

        function scheduleAutoNext(spokenText) {
            cancelAutoNext();
            if (!isAutoNextEnabled || isAiSpeaking || !isMicOn || isSubmitting) return;

            const manualInput = document.getElementById('manual-answer-input');
            if (manualInput && document.activeElement === manualInput) return;

            const wordCount = spokenText.trim().split(/\s+/).filter(Boolean).length;
            if (wordCount < 3) return;

            silenceTimeoutId = setTimeout(() => {
                if (!isAutoNextEnabled || isAiSpeaking || !isMicOn || isSubmitting) return;

                let remaining = 3;
                const badge = document.getElementById('auto-next-countdown');
                const textEl = document.getElementById('auto-next-countdown-text');
                const isLast = currentIndex === sessionQuestions.length - 1;

                textEl.textContent = `${isLast ? 'Finish' : 'Next'} in ${remaining}s...`;
                badge.classList.remove('hidden');

                countdownIntervalId = setInterval(() => {
                    remaining--;
                    if (remaining <= 0) {
                        cancelAutoNext();
                        nextQuestion();
                    } else {
                        textEl.textContent = `${isLast ? 'Finish' : 'Next'} in ${remaining}s...`;
                    }
                }, 1000);
            }, 2500);
        }

        function syncCurrentDraft() {
            const draft = questionDrafts[currentIndex];
            if (!draft) return;
            draft.spoken = [finalTranscript, interimTranscript].filter(Boolean).join(' ').trim();
            draft.typed = (document.getElementById('manual-answer-input')?.value || '').trim();
        }

        function renderQuestionPills() {
            const bars = document.getElementById('q-progress-bars');
            bars.innerHTML = sessionQuestions.map((item, i) => {
                const isCurrent = i === currentIndex;
                const isSaved = questionDrafts[i]?.saved;
                let cls = 'px-2.5 py-1 rounded-lg text-[11px] font-semibold border cursor-pointer transition-all ';
                if (isCurrent) {
                    cls += 'bg-[#1264D6] text-white border-[#1264D6] shadow-xs';
                } else if (isSaved) {
                    cls += 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100';
                } else {
                    cls += 'bg-slate-50 text-slate-500 border-slate-200 hover:bg-slate-100 hover:text-[#0F172A]';
                }
                return `<button type="button" onclick="goToQuestion(${i})" title="${item.category}" class="${cls}">Q${i + 1}${isSaved && !isCurrent ? ' ✓' : ''}</button>`;
            }).join('');
        }

        // ================= RENDER PERTANYAAN & NAVIGASI =================
        function renderQuestion(autoSpeak = true) {
            cancelAutoNext();
            const q = sessionQuestions[currentIndex];
            const total = sessionQuestions.length;
            const draft = questionDrafts[currentIndex] || { spoken: '', typed: '', saved: false, evaluation: null };

            document.getElementById('q-counter').textContent =
                `${String(currentIndex + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')}`;
            document.getElementById('q-category').textContent = q.category;

            const qTextEl = document.getElementById('q-text');
            qTextEl.classList.remove('animate-question');
            void qTextEl.offsetWidth;
            qTextEl.textContent = q.text;
            qTextEl.classList.add('animate-question');

            renderQuestionPills();

            // Update tombol Prev & Next
            const prevBtn = document.getElementById('btn-prev-q');
            if (prevBtn) prevBtn.disabled = currentIndex === 0;

            const nextBtn = document.getElementById('btn-next-q');
            if (currentIndex === total - 1) {
                nextBtn.innerHTML = '<span>Finish</span><span>✓</span>';
            } else {
                nextBtn.innerHTML = '<span>Next</span><span>→</span>';
            }

            // Restore draft transkrip & input manual pertanyaan ini
            finalTranscript = draft.spoken || '';
            interimTranscript = '';
            questionStartTime = secondsElapsed;
            const manualInput = document.getElementById('manual-answer-input');
            if (manualInput) manualInput.value = draft.typed || '';

            document.getElementById('live-transcript').textContent = finalTranscript || 'Listening to your answer...';

            const statusEl = document.getElementById('save-status');
            if (draft.saved) {
                statusEl.textContent = 'Saved';
                statusEl.classList.remove('hidden');
            } else {
                statusEl.classList.add('hidden');
            }

            if (autoSpeak) {
                setTimeout(() => speakText(q.text), 350);
            }
        }

        function toggleManualInput() {
            cancelAutoNext();
            const box = document.getElementById('manual-answer-box');
            const btn = document.getElementById('btn-type-toggle');
            const isHidden = box.classList.toggle('hidden');
            btn.textContent = isHidden ? 'Type answer' : 'Hide text box';
            if (!isHidden) {
                document.getElementById('manual-answer-input')?.focus();
            }
        }

        function getCurrentTranscript() {
            const spoken = [finalTranscript, interimTranscript].filter(Boolean).join(' ').trim();
            const typed = (document.getElementById('manual-answer-input')?.value || '').trim();
            if (spoken && typed) return `${spoken} ${typed}`.trim();
            return typed || spoken;
        }

        async function saveCurrentAnswer() {
            if (!storeAnswerUrl || !sessionQuestions[currentIndex]) return null;

            syncCurrentDraft();
            const q = sessionQuestions[currentIndex];
            const duration = Math.max(0, secondsElapsed - questionStartTime);
            const transcript = getCurrentTranscript();

            const statusEl = document.getElementById('save-status');
            statusEl.textContent = 'Saving...';
            statusEl.classList.remove('hidden');

            try {
                const res = await fetch(storeAnswerUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Accept': 'application/json',
                        'X-CSRF-TOKEN': csrfToken,
                    },
                    body: JSON.stringify({
                        question_order: currentIndex + 1,
                        question_category: q.category,
                        question_text: q.text,
                        transcript: transcript,
                        duration_seconds: duration,
                    }),
                });

                if (!res.ok) return null;
                const data = await res.json();

                if (questionDrafts[currentIndex]) {
                    questionDrafts[currentIndex].saved = true;
                    questionDrafts[currentIndex].evaluation = data.evaluation || null;
                }

                if (data.evaluation) {
                    const banner = document.getElementById('eval-feedback-banner');
                    document.getElementById('eval-score-badge').textContent = `Score: ${data.evaluation.score}/100`;
                    document.getElementById('eval-feedback-text').textContent = data.evaluation.feedback || '';
                    document.getElementById('eval-try-next').textContent = data.evaluation.try_next ? `Try next: ${data.evaluation.try_next}` : '';
                    banner.classList.remove('hidden');
                }

                statusEl.textContent = 'Saved';
                renderQuestionPills();
                return data;
            } catch (e) {
                statusEl.textContent = 'Save failed (offline)';
                return null;
            }
        }

        async function goToQuestion(targetIndex) {
            if (isSubmitting || targetIndex === currentIndex || targetIndex < 0 || targetIndex >= sessionQuestions.length) {
                return;
            }
            cancelAutoNext();
            isSubmitting = true;

            try {
                if (getCurrentTranscript()) {
                    await saveCurrentAnswer();
                } else {
                    syncCurrentDraft();
                }
                currentIndex = targetIndex;
                renderQuestion(true);
            } finally {
                isSubmitting = false;
            }
        }

        async function prevQuestion() {
            if (currentIndex > 0) {
                await goToQuestion(currentIndex - 1);
            }
        }

        async function nextQuestion() {
            if (isSubmitting) return;
            cancelAutoNext();
            isSubmitting = true;

            const nextBtn = document.getElementById('btn-next-q');
            nextBtn.disabled = true;

            try {
                await saveCurrentAnswer();

                if (currentIndex < sessionQuestions.length - 1) {
                    currentIndex++;
                    renderQuestion(true);
                } else {
                    await finishSession(true);
                }
            } finally {
                isSubmitting = false;
                nextBtn.disabled = false;
            }
        }

        async function finishSession(alreadySavedCurrent = false) {
            if (isSubmitting && !alreadySavedCurrent) return;
            cancelAutoNext();
            isSubmitting = true;

            window.speechSynthesis?.cancel();
            if (recognition) {
                try { recognition.stop(); } catch (e) {}
            }

            if (!alreadySavedCurrent) {
                await saveCurrentAnswer();
            }

            let targetUrl = dashboardUrl;
            if (finishSessionUrl) {
                try {
                    const res = await fetch(finishSessionUrl, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Accept': 'application/json',
                            'X-CSRF-TOKEN': csrfToken,
                        },
                        body: JSON.stringify({
                            duration_seconds: secondsElapsed,
                        }),
                    });
                    if (res.ok) {
                        const data = await res.json();
                        if (data.redirect_url) targetUrl = data.redirect_url;
                    }
                } catch (e) {}
            }

            if (mediaStream) {
                mediaStream.getTracks().forEach(track => track.stop());
            }
            window.location.href = targetUrl;
        }

        // ================= TIMER SESI =================
        let secondsElapsed = 0;
        setInterval(() => {
            secondsElapsed++;
            const mins = String(Math.floor(secondsElapsed / 60)).padStart(2, '0');
            const secs = String(secondsElapsed % 60).padStart(2, '0');
            document.getElementById('session-timer').textContent = `${mins}:${secs}`;
        }, 1000);

        // Pastikan daftar suara browser sudah termuat sebelum bicara
        if ('speechSynthesis' in window) {
            window.speechSynthesis.onvoiceschanged = () => {};
        }

        document.addEventListener('DOMContentLoaded', () => {
            initCamera();
            renderQuestion(true);
        });
    </script>
</body>
</html>