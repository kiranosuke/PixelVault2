/* PixelVault v2 — маленькие UX-улучшения без внешних библиотек */
(function () {
    'use strict';

    /* ---------- Тема: тёмная / светлая ---------- */
    var toggle = document.getElementById('theme-toggle');
    function applyThemeIcon() {
        if (!toggle) return;
        var light = document.documentElement.dataset.theme === 'light';
        toggle.textContent = light ? '☀️' : '🌙';
        toggle.title = light ? 'Тёмная тема' : 'Светлая тема';
    }
    applyThemeIcon();
    if (toggle) {
        toggle.addEventListener('click', function () {
            var next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
            document.documentElement.dataset.theme = next;
            try { localStorage.setItem('pv-theme', next); } catch (e) { /* noop */ }
            applyThemeIcon();
        });
    }

    /* ---------- Всплывающие уведомления ---------- */
    function hideToast(toast) {
        if (!toast || toast.classList.contains('hiding')) return;
        toast.classList.add('hiding');
        window.setTimeout(function () { toast.remove(); }, 260);
    }
    document.querySelectorAll('.toast').forEach(function (toast) {
        var close = toast.querySelector('.toast-close');
        if (close) close.addEventListener('click', function () { hideToast(toast); });
        window.setTimeout(function () { hideToast(toast); }, 6000);
    });

    /* ---------- Цена с налогом обновляется без перезагрузки ---------- */
    function money(value) { return '$' + Number(value).toFixed(2); }

    function updatePrices(scope) {
        scope.querySelectorAll('.js-tax').forEach(function (box) {
            var area = box.closest('.buy-form, .detail-purchase') || document;
            var base = parseFloat(box.dataset.price || '0');
            var tax = parseFloat(box.dataset.tax || '0');
            if (isNaN(base) || isNaN(tax)) {
                var row = area.querySelector('.price-row');
                if (row) {
                    base = parseFloat(row.dataset.price || '0');
                    tax = parseFloat(row.dataset.tax || '0');
                }
            }
            var total = base + (box.checked ? tax : 0);
            area.querySelectorAll('.js-price').forEach(function (el) { el.textContent = money(total); });
            area.querySelectorAll('.js-price-value').forEach(function (el) { el.textContent = total.toFixed(2); });
            area.querySelectorAll('.tax-note').forEach(function (el) {
                el.textContent = box.checked ? 'с налогом 5%' : 'без налога';
            });
        });
    }

    /* data-price/data-tax могут быть на самой цене или на строке цены */
    document.querySelectorAll('.price-row[data-price]').forEach(function (row) {
        row.querySelectorAll('.js-price').forEach(function (el) {
            if (!el.dataset.price) el.dataset.price = row.dataset.price;
            if (!el.dataset.tax) el.dataset.tax = row.dataset.tax;
        });
    });
    updatePrices(document);
    document.querySelectorAll('.js-tax').forEach(function (box) {
        box.addEventListener('change', function () {
            var area = box.closest('.buy-form, .detail-purchase') || document;
            updatePrices(area);
        });
    });

    /* ---------- Автоотправка сортировки ---------- */
    document.querySelectorAll('[data-autosubmit]').forEach(function (select) {
        select.addEventListener('change', function () {
            if (select.form) select.form.submit();
        });
    });

    /* ---------- Лёгкий акцент при наведении на карточку ---------- */
    document.querySelectorAll('.card').forEach(function (card) {
        card.addEventListener('mouseenter', function () { card.style.willChange = 'transform'; });
        card.addEventListener('mouseleave', function () { card.style.willChange = ''; });
    });
})();
