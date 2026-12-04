package refunddesk

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class DecisionTest {
    @Test fun declinesAmountsEndingIn13Cents() {
        assertEquals(Outcome.DECLINED, decide(2013)); assertEquals(Outcome.DECLINED, decide(13))
        assertEquals(Outcome.SETTLED, decide(2000)); assertEquals(Outcome.SETTLED, decide(2113))
    }
    @Test fun extractsFlatJsonFields() {
        val j = """{"refund_id":"r-1","amount_cents": 2500,"task_token":"abc\"d"}"""
        assertEquals("r-1", field(j, "refund_id")); assertEquals("2500", field(j, "amount_cents")); assertNull(field(j, "missing"))
    }
}
