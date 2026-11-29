<header class="sticky top-0 z-50 w-full bg-white/95 backdrop-blur-md border-b border-slate-200/80 transition-all">
    <nav class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 sm:h-20 flex items-center justify-between" aria-label="Navigasi Utama">

        <!-- Kiri: Brand Logo CAKAP! (Solid Brand Palette, Tanpa Gradien Pelangi R-01) -->
        <a href="{{ url('/') }}" class="flex items-center gap-2.5 group no-underline shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1264D6] rounded-xl p-1">
            <span class="w-8 h-8 rounded-lg bg-[#1264D6] flex items-center justify-center font-bold text-white text-sm shadow-sm group-hover:bg-[#0E52B3] transition-colors">
                C
            </span>
            <span class="text-xl sm:text-2xl font-bold tracking-tight text-[#061E3E]">
                CAKAP<span class="text-[#1264D6]">!</span>
            </span>
        </a>

        <!-- Tengah: Tautan Menu dengan Destinasi Riil (R-24 & R-26) -->
        <div class="hidden md:flex items-center gap-1 lg:gap-2">
            <a
                href="{{ url('/') }}"
                class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors no-underline {{ request()->is('/') && !request()->has('katalog') ? 'text-[#1264D6] font-semibold bg-blue-50/70' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50' }}"
            >
                Beranda
            </a>

            <a
                href="{{ url('/#katalog-role') }}"
                class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors no-underline text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            >
                Katalog Karir
            </a>

            <a
                href="{{ url('/#alur-simulasi') }}"
                class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors no-underline text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            >
                Alur Simulasi
            </a>

            @auth
                <a
                    href="{{ route('dashboard') }}"
                    class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors no-underline {{ request()->routeIs('dashboard') ? 'text-[#1264D6] font-semibold bg-blue-50/70' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50' }}"
                >
                    Dashboard
                </a>
            @endauth

            <a
                href="{{ url('/#bantuan') }}"
                class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-colors no-underline text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            >
                Bantuan & FAQ
            </a>
        </div>

        <!-- Kanan: Tombol Aksi / Profil Terautentikasi -->
        <div class="hidden md:flex items-center gap-3 shrink-0">
            @guest
                <a
                    href="{{ route('login') }}"
                    class="px-4 py-2 text-xs sm:text-sm font-semibold text-slate-700 hover:text-[#1264D6] transition-colors no-underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1264D6] rounded-xl"
                >
                    Masuk
                </a>
                <a
                    href="{{ route('register') }}"
                    class="px-5 py-2.5 rounded-xl bg-[#1264D6] hover:bg-[#0E52B3] active:bg-[#0B3D80] text-white text-xs sm:text-sm font-semibold shadow-sm transition-colors no-underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1264D6] focus-visible:ring-offset-2"
                >
                    Daftar Akun
                </a>
            @else
                <!-- Profil Dropdown User -->
                <div class="relative">
                    <button
                        type="button"
                        id="user-menu-button"
                        onclick="toggleProfileMenu()"
                        aria-expanded="false"
                        aria-haspopup="true"
                        aria-label="Menu akun pengguna"
                        class="flex items-center gap-2.5 pl-2 pr-3 py-1.5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 shadow-sm transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1264D6]"
                    >
                        <span class="w-7 h-7 rounded-lg bg-blue-100 text-[#1264D6] font-bold text-xs flex items-center justify-center uppercase">
                            {{ substr(Auth::user()->first_name ?? Auth::user()->username ?? 'U', 0, 1) }}
                        </span>
                        <span class="text-xs sm:text-sm font-semibold text-slate-800 max-w-[130px] truncate">
                            {{ Auth::user()->first_name ?? Auth::user()->username }}
                        </span>
                        <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 8.25l-7.5 7.5-7.5-7.5"/>
                        </svg>
                    </button>

                    <!-- Menu Dropdown -->
                    <div 
                        id="profile-dropdown" 
                        role="menu"
                        aria-orientation="vertical"
                        aria-labelledby="user-menu-button"
                        class="hidden absolute right-0 mt-2 w-56 bg-white rounded-xl border border-slate-200/90 shadow-lg py-1.5 z-50"
                    >
                        <div class="px-3.5 py-2.5 border-b border-slate-100 bg-slate-50/50">
                            <p class="text-[11px] text-slate-400 uppercase tracking-wider font-semibold m-0">Pengguna Aktif</p>
                            <p class="text-xs font-bold text-slate-900 truncate m-0 mt-0.5">{{ Auth::user()->first_name }} {{ Auth::user()->last_name }}</p>
                            <p class="text-[11px] text-slate-500 truncate m-0">@ {{ Auth::user()->username }}</p>
                        </div>

                        <a 
                            href="{{ route('dashboard') }}" 
                            role="menuitem"
                            class="flex items-center gap-2.5 px-3.5 py-2.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-[#1264D6] no-underline transition-colors"
                        >
                            <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z"/></svg>
                            <span>Dashboard Simulasi</span>
                        </a>

                        <div class="my-1 border-t border-slate-100"></div>

                        <form action="{{ route('logout') }}" method="POST" class="m-0">
                            @csrf
                            <button 
                                type="submit" 
                                role="menuitem"
                                class="w-full text-left flex items-center gap-2.5 px-3.5 py-2 text-xs text-red-600 hover:bg-red-50 bg-transparent border-0 cursor-pointer font-medium transition-colors"
                            >
                                <svg class="w-4 h-4 text-red-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15M12 9l-3 3m0 0l3 3m-3-3h12.75"/></svg>
                                <span>Keluar dari Akun</span>
                            </button>
                        </form>
                    </div>
                </div>
            @endguest
        </div>

        <!-- Tombol Menu Mobile -->
        <button
            type="button"
            onclick="toggleMobileMenu()"
            aria-label="Buka menu navigasi"
            aria-controls="mobile-menu"
            aria-expanded="false"
            id="mobile-menu-trigger"
            class="md:hidden p-2 rounded-xl text-slate-700 hover:bg-slate-100 bg-transparent border-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1264D6]"
        >
            <svg class="w-6 h-6" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5"/>
            </svg>
        </button>
    </nav>

    <!-- Drawer Menu Mobile (Target Sentuh Min. 44px R-03) -->
    <div id="mobile-menu" class="hidden md:hidden bg-white border-t border-slate-200 px-4 pt-3 pb-5 space-y-1 shadow-lg">
        <a 
            href="{{ url('/') }}" 
            class="block px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium no-underline {{ request()->is('/') ? 'bg-blue-50 text-[#1264D6] font-semibold' : 'text-slate-700 hover:bg-slate-50' }}"
        >
            Beranda
        </a>

        <a 
            href="{{ url('/#katalog-role') }}" 
            class="block px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium no-underline text-slate-700 hover:bg-slate-50"
        >
            Katalog Karir
        </a>

        <a 
            href="{{ url('/#alur-simulasi') }}" 
            class="block px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium no-underline text-slate-700 hover:bg-slate-50"
        >
            Alur Simulasi
        </a>

        @auth
            <a 
                href="{{ route('dashboard') }}" 
                class="block px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium no-underline {{ request()->routeIs('dashboard') ? 'bg-blue-50 text-[#1264D6] font-semibold' : 'text-slate-700 hover:bg-slate-50' }}"
            >
                Dashboard
            </a>
        @endauth

        <a 
            href="{{ url('/#bantuan') }}" 
            class="block px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium no-underline text-slate-700 hover:bg-slate-50"
        >
            Bantuan & FAQ
        </a>

        <div class="pt-3 border-t border-slate-100 flex flex-col gap-2">
            @guest
                <a href="{{ route('login') }}" class="w-full h-11 flex items-center justify-center rounded-xl border border-slate-300 text-slate-700 text-xs sm:text-sm font-semibold no-underline hover:bg-slate-50">
                    Masuk
                </a>
                <a href="{{ route('register') }}" class="w-full h-11 flex items-center justify-center rounded-xl bg-[#1264D6] text-white text-xs sm:text-sm font-semibold no-underline hover:bg-[#0E52B3]">
                    Daftar Akun
                </a>
            @else
                <form action="{{ route('logout') }}" method="POST" class="m-0">
                    @csrf
                    <button type="submit" class="w-full h-11 flex items-center px-3 rounded-xl text-xs sm:text-sm font-semibold text-red-600 bg-transparent border-0 cursor-pointer hover:bg-red-50">
                        Keluar dari Akun
                    </button>
                </form>
            @endguest
        </div>
    </div>
</header>

<script>
    function toggleProfileMenu() {
        const menu = document.getElementById('profile-dropdown');
        const button = document.getElementById('user-menu-button');
        if (menu) {
            const isExpanded = menu.classList.toggle('hidden');
            if (button) button.setAttribute('aria-expanded', !isExpanded ? 'true' : 'false');
        }
    }

    function toggleMobileMenu() {
        const menu = document.getElementById('mobile-menu');
        const button = document.getElementById('mobile-menu-trigger');
        if (menu) {
            const isExpanded = menu.classList.toggle('hidden');
            if (button) button.setAttribute('aria-expanded', !isExpanded ? 'true' : 'false');
        }
    }

    document.addEventListener('click', function (e) {
        const dropdown = document.getElementById('profile-dropdown');
        const button = document.getElementById('user-menu-button');
        if (dropdown && button && !button.contains(e.target) && !dropdown.contains(e.target)) {
            dropdown.classList.add('hidden');
            button.setAttribute('aria-expanded', 'false');
        }
    });

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            const dropdown = document.getElementById('profile-dropdown');
            const button = document.getElementById('user-menu-button');
            if (dropdown && !dropdown.classList.contains('hidden')) {
                dropdown.classList.add('hidden');
                if (button) {
                    button.setAttribute('aria-expanded', 'false');
                    button.focus();
                }
            }
        }
    });
</script>
