"""Gateway adapter pattern (plan section 12.3).

Each adapter implements create_order and verify_webhook. Real provider
integrations replace the placeholders without touching source modules.
"""


class GatewayAdapter:
    code = ""

    def create_order(self, payment_order, config):
        """Return {"gateway_order_id": ..., "checkout_url": ...}."""
        raise NotImplementedError

    def verify_webhook(self, payload, headers, config):
        """Return True when the webhook signature is valid."""
        raise NotImplementedError


class MockGatewayAdapter(GatewayAdapter):
    """Deterministic adapter for development and automated tests."""

    code = "mock"

    def create_order(self, payment_order, config):
        return {
            "gateway_order_id": f"mock_order_{payment_order.id.hex[:12]}",
            "checkout_url": f"https://pay.example.test/checkout/{payment_order.id}",
        }

    def verify_webhook(self, payload, headers, config):
        expected = config.get("webhook_secret", "")
        return bool(expected) and payload.get("signature") == expected


class RazorpayAdapter(GatewayAdapter):
    code = "razorpay"

    def create_order(self, payment_order, config):
        raise NotImplementedError("Razorpay SDK integration pending (Phase 8 rollout).")

    def verify_webhook(self, payload, headers, config):
        raise NotImplementedError("Razorpay HMAC verification pending (Phase 8 rollout).")


class CashfreeAdapter(GatewayAdapter):
    code = "cashfree"

    def create_order(self, payment_order, config):
        raise NotImplementedError("Cashfree integration pending (Phase 8 rollout).")

    def verify_webhook(self, payload, headers, config):
        raise NotImplementedError("Cashfree verification pending (Phase 8 rollout).")


_ADAPTERS = {
    adapter.code: adapter()
    for adapter in (MockGatewayAdapter, RazorpayAdapter, CashfreeAdapter)
}


def get_adapter(code):
    adapter = _ADAPTERS.get(code)
    if adapter is None:
        raise KeyError(f"No payment adapter registered for gateway '{code}'.")
    return adapter
