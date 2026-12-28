# Edge Store: what the numbers mean, and what they do not

Read this before trusting any figure about the store. Every line here is a reason a dashboard can look
right and be wrong.

## Printlet's revenue field is not the store's revenue

The customer pays before printing, by Vodafone Cash or InstaPay, into Andrew's personal wallet. Printlet
never sees that money. Printlet's store is on the **Manual** channel, so its revenue, COD collected and
wallet balance read **EGP 0** no matter how many orders exist, because the money never passes through it.

Do not read Printlet's revenue, profit, COD or wallet numbers as store sales. They are zero by
construction, not by performance. The only true revenue figure is the money received on the wallet, and
that has no ledger yet.

If this is ever to be measured, the order has to be recorded as paid-outside-Printlet at the moment it is
confirmed, with the amount, the date and the payment method, in one place.

## The 10% bundle discount is calculated in conversation and recorded nowhere

The store says «خصم 10٪ عند طلب قطعتين أو أكتر». Nothing applies it automatically: it is applied by hand
when the order is confirmed, and nothing writes it down. So:

- The listed prices are not what the customer pays on a bundle.
- Printlet's order total, if an order is ever placed, will not match the money received.
- Any future report that multiplies units by price will overstate revenue by 10% on every bundle.

## Orders arrive in Andrew's personal Telegram

The order button on the store opens `t.me/Andygamall`, a private chat with him. So an order is a message
in one person's DMs: not logged, not visible to anyone else, and not countable. Until the route changes,
"orders" is a number nobody can produce.

A replacement route must receive and log the order before the public button changes. Every option
(a form on the site, a Telegram bot, a WhatsApp line) collects customer name, address and phone, which is
Andrew's decision to authorise, not the agent's.

## The store has never been live

As of 27 December 2026 the Printlet setup guide reads **2 of 4**: the merchant account exists, but the
store identity is not set, no design has been created, and no order has ever been placed. The membership
is the Free plan, active since 27 November 2026. Zero orders in that period is therefore an unlaunched
store, not a demand signal.

## Payment model

Prepaid is the standing model: the customer pays first, then the order is printed. The site does not
offer cash on delivery and is not being changed to. Shipping rates, the 14 and 30 day return terms and
the free cancellation before printing are the owner's and are not changed by anyone else.
