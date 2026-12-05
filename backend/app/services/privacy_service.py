from backend.app.services.rule_engine import rule_engine

class PrivacyService:
    def __init__(self):
        self.privacy_rules = rule_engine.privacy_rules

    def get_policy(self, policy_name: str = "standard") -> dict:
        policies = self.privacy_rules.get("policies", {})
        if policy_name in policies:
            return policies[policy_name]
        return policies.get("standard", {
            "name": "Standard Adaptive Policy",
            "encrypt_levels": ["HIGH", "CRITICAL"]
        })

    def should_encrypt(self, roi: dict, policy_name: str = "standard", custom_ids: list = None) -> bool:
        """
        Determines whether an ROI should be selectively encrypted according to active policy
        or custom selection.
        """
        if custom_ids is not None:
            return roi["id"] in custom_ids

        policy = self.get_policy(policy_name)
        target_levels = policy.get("encrypt_levels", ["HIGH", "CRITICAL"])
        return roi.get("privacy_level") in target_levels

privacy_service = PrivacyService()
