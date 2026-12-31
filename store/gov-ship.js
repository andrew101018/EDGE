/* EDGE Store: show the delivered total before the customer leaves for Telegram,
   put the whole order into the Telegram message, and record every attempt.
   Shipping rates are Printlet's own, read from its checkout on 28 Dec 2026.
   The two-piece rule (75 flat, 120 to far regions) is the store's own published
   rule, not a Printlet rate. No price here is invented and no price is changed.
   31 Dec 2026: the order message now carries design, colour, size, quantity,
   governorate and total. */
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

    // The store's published two-piece rule (see the shipping line on every page).
    var FAR_RATE = 185;
    var FLAT_2PLUS = 75;
    var FLAT_2PLUS_FAR = 120;
    var TELEGRAM = 'https://t.me/Andygamall';

    function injectStyle() {
        if (document.getElementById('gov-ship-style')) return;
        var st = document.createElement('style');
        st.id = 'gov-ship-style';
        st.textContent =
            '.gov-ship{margin-top:8px}' +
            '.gov-ship select.gov-pick{width:100%;background:#11161d;color:#e9eef5;border:1px solid #2a323d;' +
            'border-radius:10px;padding:9px 10px;font:inherit;font-size:14px}' +
            '.gov-ship .gov-qty{display:flex;align-items:center;gap:8px;margin-top:8px}' +
            '.gov-ship .gov-qty .q-btn{width:34px;height:34px;border-radius:9px;border:1px solid #2a323d;' +
            'background:#11161d;color:#e9eef5;font:inherit;font-size:18px;font-weight:800;line-height:1;cursor:pointer}' +
            '.gov-ship .gov-qty .gov-qty-val{min-width:26px;text-align:center;font-weight:800;font-size:15px}' +
            '.gov-ship .gov-qty .q-lbl{color:#9aa6b5;font-size:13px}' +
            '.gov-ship .gov-total{margin-top:6px;font-size:14px;font-weight:700;color:#f5a524}';
        document.head.appendChild(st);
    }

    function asciiDigits(s) {
        return String(s || '').replace(/[\u0660-\u0669]/g, function (d) {
            return String(d.charCodeAt(0) - 0x0660);
        });
    }

    function priceOf(card) {
        var w = card.querySelector('.ob');
        if (w && w.dataset && w.dataset.p) {
            var n = parseInt(asciiDigits(w.dataset.p), 10);
            if (n) return n;
        }
        var el = card.querySelector('.price');
        var m = el ? asciiDigits(el.textContent).match(/(\d{3,4})/) : null;
        return m ? parseInt(m[1], 10) : 0;
    }

    function qtyOf(card) {
        var el = card.querySelector('.gov-qty-val');
        var n = el ? parseInt(asciiDigits(el.textContent), 10) : 1;
        return (n && n > 0) ? n : 1;
    }

    function govOf(card) {
        var s = card.querySelector('.gov-pick');
        return s ? s.value : '';
    }

    function sizeOf(card) {
        var el = card.querySelector('.sizes .on');
        return el ? el.textContent.trim() : '';
    }

    function shipFor(city, qty) {
        if (!city) return null;
        var r = RATES[city];
        if (typeof r !== 'number') return null;
        if (qty >= 2) return r === FAR_RATE ? FLAT_2PLUS_FAR : FLAT_2PLUS;
        return r;
    }

    function totals(card) {
        var price = priceOf(card);
        var qty = qtyOf(card);
        var city = govOf(card);
        var ship = shipFor(city, qty);
        var items = price * qty;
        return {
            price: price, qty: qty, city: city, ship: ship, items: items,
            total: ship === null ? null : items + ship
        };
    }

    function renderTotal(card) {
        var out = card.querySelector('.gov-total');
        if (!out) return;
        var t = totals(card);
        if (!t.city) {
            out.textContent = t.qty > 1
                ? ('الكمية ' + t.qty + ' · اختار محافظتك تعرف الإجمالي مع الشحن')
                : '';
            return;
        }
        if (t.qty > 1) {
            out.textContent = 'الشحن ' + t.ship + ' جنيه · القطع ' + t.items +
                ' جنيه · الإجمالي قبل الخصم ' + t.total + ' جنيه · خصم القطعتين بيتحسب في التأكيد';
        } else {
            out.textContent = 'الشحن ' + t.ship + ' جنيه · الإجمالي قبل الخصم ' + t.total + ' جنيه';
        }
    }

    // The whole order, in the words the customer would otherwise have to type.
    function orderText(card) {
        var w = card.querySelector('.ob') || card;
        var d = (w && w.dataset) ? w.dataset : {};
        var t = totals(card);
        var size = sizeOf(card);
        var name = (d.n || '').trim();
        var ka = (d.ka || '').trim();
        var col = (d.c || '').trim();
        var head = name || 'قطعة EDGE';
        if (ka) head += ' — ' + ka;
        if (col) head += ' · ' + col;
        var lines = ['أهلا EDGE، عايز أطلب:', head];
        if (size) lines.push('المقاس: ' + size);
        lines.push('الكمية: ' + t.qty);
        lines.push('المحافظة: ' + (t.city ? (AR[t.city] || t.city) : 'لسه مختارش'));
        if (t.city) {
            if (t.qty > 1) {
                lines.push('السعر: ' + t.price + ' × ' + t.qty + ' = ' + t.items +
                    ' جنيه + شحن ' + t.ship + ' = ' + t.total + ' جنيه');
                lines.push('(خصم القطعتين بيتحسب في التأكيد)');
            } else {
                lines.push('السعر: ' + t.price + ' جنيه + شحن ' + t.ship + ' = ' + t.total + ' جنيه');
            }
        } else {
            lines.push('السعر: ' + t.price + (t.qty > 1 ? ' × ' + t.qty + ' = ' + t.items : '') +
                ' جنيه + الشحن حسب المحافظة');
        }
        return lines.join('\n');
    }

    function linkFor(card) {
        return TELEGRAM + '?text=' + encodeURIComponent(orderText(card));
    }

    function syncLink(card) {
        var a = card.querySelector('.ob-tg');
        if (a) a.setAttribute('href', linkFor(card));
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

        var qtyRow = document.createElement('div');
        qtyRow.className = 'gov-qty';
        qtyRow.innerHTML =
            '<button type="button" class="q-btn" data-d="-1" aria-label="أقل">−</button>' +
            '<span class="gov-qty-val">1</span>' +
            '<button type="button" class="q-btn" data-d="1" aria-label="أكتر">+</button>' +
            '<span class="q-lbl">الكمية</span>';

        var out = document.createElement('div');
        out.className = 'gov-total';

        sel.addEventListener('change', function () {
            renderTotal(card);
            syncLink(card);
        });
        qtyRow.addEventListener('click', function (e) {
            var b = e.target && e.target.closest ? e.target.closest('.q-btn') : null;
            if (!b) return;
            e.preventDefault();
            var val = card.querySelector('.gov-qty-val');
            if (!val) return;
            var n = qtyOf(card) + parseInt(b.dataset.d, 10);
            if (n < 1) n = 1;
            if (n > 10) n = 10;
            val.textContent = String(n);
            renderTotal(card);
            syncLink(card);
        });
        card.addEventListener('click', function (e) {
            if (e.target && e.target.closest && e.target.closest('.sizes')) {
                setTimeout(function () { syncLink(card); }, 0);
            }
        });

        box.appendChild(sel);
        box.appendChild(qtyRow);
        box.appendChild(out);
        // the total has to be read before the order buttons, not after them
        var order = card.querySelector('.ob') || card.querySelector('.buy');
        if (order && order.parentNode) {
            order.parentNode.insertBefore(box, order);
        } else {
            meta.appendChild(box);
        }
        renderTotal(card);
        syncLink(card);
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

    // The order link is built here, from what the customer actually picked.
    document.addEventListener('click', function (e) {
        var a = e.target && e.target.closest ? e.target.closest('.ob-tg') : null;
        if (!a) return;
        var card = a.closest('.card');
        if (!card) return;
        var url = linkFor(card);
        a.setAttribute('href', url);
        e.preventDefault();
        var win = null;
        try { win = window.open(url, '_blank', 'noopener'); } catch (err) { win = null; }
        if (!win) { window.location.href = url; }
        setTimeout(function () { syncLink(card); }, 0);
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
