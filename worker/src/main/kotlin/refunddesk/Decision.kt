package refunddesk

enum class Outcome { SETTLED, DECLINED }

/** Stand-in payment processor rule: amounts ending in 13 cents (mod 1000) are declined, everything else settles. */
fun decide(amountCents: Long): Outcome = if (amountCents % 1000 == 13L) Outcome.DECLINED else Outcome.SETTLED
