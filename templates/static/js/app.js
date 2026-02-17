(function () {
    var body = document.body;
    var toggle = document.querySelector("[data-menu-toggle]");
    var sidebar = document.querySelector("[data-sidebar]");
    var sidebarLinks = document.querySelectorAll("[data-sidebar] .sidebar__link");
    var isMobile = window.matchMedia("(max-width: 1000px)");

    function setToggleState() {
        if (!toggle) {
            return;
        }

        var expanded = isMobile.matches ? body.classList.contains("menu-open") : !body.classList.contains("sidebar-collapsed");
        toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
    }

    function applySavedDesktopSidebarState() {
        if (!sidebar || isMobile.matches) {
            return;
        }

        try {
            if (window.localStorage.getItem("petfeedSidebarCollapsed") === "1") {
                body.classList.add("sidebar-collapsed");
            }
        } catch (error) {
            // Ignore localStorage access errors.
        }
    }

    applySavedDesktopSidebarState();
    setToggleState();

    if (toggle && sidebar) {
        toggle.addEventListener("click", function () {
            if (isMobile.matches) {
                body.classList.toggle("menu-open");
                setToggleState();
                return;
            }

            body.classList.toggle("sidebar-collapsed");
            body.classList.remove("menu-open");

            try {
                var collapsed = body.classList.contains("sidebar-collapsed");
                window.localStorage.setItem("petfeedSidebarCollapsed", collapsed ? "1" : "0");
            } catch (error) {
                // Ignore localStorage access errors.
            }

            setToggleState();
        });

        sidebarLinks.forEach(function (link) {
            link.addEventListener("click", function () {
                if (!isMobile.matches) {
                    return;
                }
                body.classList.remove("menu-open");
                setToggleState();
            });
        });
    }

    function handleViewportChange(event) {
        if (event.matches) {
            body.classList.remove("menu-open");
        } else {
            body.classList.remove("menu-open");
            applySavedDesktopSidebarState();
        }
        setToggleState();
    }

    if (typeof isMobile.addEventListener === "function") {
        isMobile.addEventListener("change", handleViewportChange);
    } else if (typeof isMobile.addListener === "function") {
        isMobile.addListener(handleViewportChange);
    }

    var avatarInput = document.querySelector("#id_avatar");
    var avatarPreview = document.querySelector("[data-avatar-preview]");
    var avatarFallback = document.querySelector("#profile-avatar-fallback");

    if (!avatarInput || !avatarPreview) {
        return;
    }

    avatarInput.addEventListener("change", function (event) {
        var input = event.target;
        if (!input || !input.files || !input.files[0]) {
            return;
        }

        var selectedFile = input.files[0];
        var previewUrl = URL.createObjectURL(selectedFile);
        avatarPreview.src = previewUrl;
        avatarPreview.classList.remove("is-hidden");

        if (avatarFallback) {
            avatarFallback.classList.add("is-hidden");
        }
    });
})();
