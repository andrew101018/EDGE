/* EDGE Store: show the delivered total before the customer leaves for Telegram,
   and record every attempt to order.
   Shipping rates are Printlet's own, read from its checkout on 28 Dec 2026.
   No price here is invented and no price is changed. */
(function () {
    'use strict';

    // Printlet governorate rates, read from the Printlet checkout on 28 Dec 2026.
    var RATES = {
        'Cairo': 80, 'Giza': 80,
        'Alexandria': 90, 'Beheira': 90, 'Dakahlia': 90, 'Damietta': 90,
        'Gharbia': 90, 'Kafr El Sheikh': 90, 'Monufia': 90, 'Qaliubiya': 90,
        'Sharkia': 90, 'Ismailia': 90, 'Port Said': 90, 'Suez': 90,
        'Beni Suef': 95, 'Fayoum': 95, 'Minya': 95,
        'Assiut': 125, 'Qena': 125, 'Sohag': 125,
        'Aswan': 185, 'Luxor': 185, 'Matrouh': 185, 'New Valley': 185,
        'Red Sea': 185, 'South Sinai': 185, 'North Coast': 185
    };

    var AR = {
        'Cairo': 'القاهرة', 'Giza': 'الجيزة', 'Alexandria': 'الإسكندرية',
        'Beheira': 'البحيرة', 'Dakahlia': 'الدقهلية', 'Damietta': 'دمياط',
        'Gharbia': 'الغربية', 'Kafr El Sheikh': 'كفر الشيخ', 'Monufia': 'المنوفية',
        'Qaliubiya': 'القليوبية', 'Sharkia': 'الشرقية', 'Ismailia': 'الإسماعيلية',
        'Port Said': 'بورسعيد', 'Suez': 'السويس', 'Beni Suef': 'بني سويف',
        'Fayoum': 'الفيوم', 'Minya': 'المنيا', 'Assiut': 'أسيوط', 'Qena': 'قنا',
        'Sohag': 'سوهاج', 'Aswan': 'أسوان', 'Luxor': 'الأقصر', 'Matrouh': 'مطروح',
        'New Valley': 'الوادي الجديد', 'Red Sea': 'البحر الأحمر',
        'South Sinai': 'جنوب سيناء', 'North Coast': 'الساحل الشمالي'
    };


    function injectStyle() {
        if (document.getElementById('gov-ship-style')) return;
        var st = document.createElement('style');
        st.id = 'gov-ship-style';
        st.textContent =
            '.gov-ship{margin-top:8px}' +
            '.gov-ship select.gov-pick{width:100%;background:#11161d;color:#e9eef5;border:1px solid #2a323d;' +
            'border-radius:10px;padding:9px 10px;font:inherit;font-size:14px}' +
            '.gov-ship .gov-total{margin-top:6px;font-size:14px;font-weight:700;color:#f5a524}';
        document.head.appendChild(st);
    }

    function asciiDigits(s) {
        return String(s || '').replace(/[\u0660-\u0669]/g, function (d) {
            return String(d.charCodeAt(0) - 0x0660);
        });
    }

    function priceOf(card) {
        var m = asciiDigits(card.textContent).match(/(\d{3,4})\s*جنيه/);
        return m ? parseInt(m[1], 10) : 0;
    }

    function build(card) {
        if (card.querySelector('.gov-ship')) return;
        // only the cards a customer can order from, not the catalogue summaries
        if (!card.querySelector('.ob-tg') && !card.querySelector('.sizes')) return;
        var price = priceOf(card);
        if (!price) return;
        var meta = card.querySelector('.meta') || card;
        var box = document.createElement('div');
        box.className = 'gov-ship';
        var sel = document.createElement('select');
        sel.className = 'gov-pick';
        sel.setAttribute('aria-label', 'المحافظة');
        sel.innerHTML = '<option value="">الشحن لمحافظتك؟</option>';
        Object.keys(RATES).sort(function (a, b) { return RATES[a] - RATES[b] || a.localeCompare(b); })
            .forEach(function (city) {
                var o = document.createElement('option');
                o.value = city;
                o.textContent = (AR[city] || city) + ' · ' + RATES[city] + ' جنيه';
                sel.appendChild(o);
            });
        var out = document.createElement('div');
        out.className = 'gov-total';
        sel.addEventListener('change', function () {
            var city = sel.value;
            if (!city) { out.textContent = ''; return; }
            var ship = RATES[city] || 0;
            out.textContent = 'الشحن ' + ship + ' جنيه · الإجمالي ' + (price + ship) + ' جنيه';
        });
        box.appendChild(sel);
        box.appendChild(out);
        // the total has to be read before the order buttons, not after them
        var order = card.querySelector('.ob') || card.querySelector('.buy');
        if (order && order.parentNode) {
            order.parentNode.insertBefore(box, order);
        } else {
            meta.appendChild(box);
        }
    }

    function sweep() {
        injectStyle();
        var cards = document.querySelectorAll('.card');
        for (var i = 0; i < cards.length; i++) build(cards[i]);
    }

    // Every attempt to order is recorded, whether or not the customer sends the message.
    function logAttempt(card, channel) {
        try {
            var name = '';
            var el = card && card.querySelector('h3, .meta h3, .name');
            if (el) name = el.textContent.trim();
            if (window.goatcounter && window.goatcounter.count) {
                window.goatcounter.count({
                    path: 'order-attempt/' + channel + '/' + (name || 'unknown').replace(/\s+/g, '-'),
                    event: true
                });
            }
        } catch (e) {}
    }

    document.addEventListener('click', function (e) {
        var a = e.target && e.target.closest ? e.target.closest('.ob-tg, .ob-ig, .ob-fb') : null;
        if (!a) return;
        var card = a.closest('.card') || a.closest('.buy') || a.closest('article');
        var channel = a.classList.contains('ob-tg') ? 'telegram' : (a.classList.contains('ob-ig') ? 'instagram' : 'facebook');
        logAttempt(card, channel);
    }, true);

    if (window.MutationObserver) {
        var mo = new MutationObserver(function () { sweep(); });
        mo.observe(document.documentElement, { childList: true, subtree: true });
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', sweep);
    } else {
        sweep();
    }
    setTimeout(sweep, 1200);
    setTimeout(sweep, 3000);
})();
