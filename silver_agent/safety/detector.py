"""High-risk operation detector for Silver Agent."""

from typing import Any


class HighRiskDetector:
    """
    Detector for high-risk operations.

    Identifies payment, transfer, and deletion operations
    that require user confirmation.
    """

    def __init__(self, safety_policy: Any):
        """
        Initialize high-risk detector.

        Args:
            safety_policy: Safety policy configuration.
        """
        self.safety_policy = safety_policy

    def detect_payment_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect payment operations.

        Args:
            action: Action dictionary to check.

        Returns:
            True if payment operation is detected.
        """
        # TODO: Implement payment detection
        payment_keywords = [
            "支付",
            "付款",
            "购买",
            "充值",
            "pay",
            "payment",
            "purchase",
        ]
        action_str = str(action).lower()
        return any(keyword in action_str for keyword in payment_keywords)

    def detect_transfer_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect transfer operations.

        Args:
            action: Action dictionary to check.

        Returns:
            True if transfer operation is detected.
        """
        # TODO: Implement transfer detection
        transfer_keywords = ["转账", "转出", "transfer", "send money"]
        action_str = str(action).lower()
        return any(keyword in action_str for keyword in transfer_keywords)

    def detect_deletion_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect deletion operations.

        Args:
            action: Action dictionary to check.

        Returns:
            True if deletion operation is detected.
        """
        # TODO: Implement deletion detection
        deletion_keywords = ["删除", "删除", "del", "delete", "remove"]
        action_str = str(action).lower()
        return any(keyword in action_str for keyword in deletion_keywords)

    def check_high_risk(self, action: dict[str, Any]) -> tuple[bool, str]:
        """
        Check if action is high-risk.

        Args:
            action: Action dictionary to check.

        Returns:
            Tuple of (is_high_risk, risk_type).
        """
        if self.detect_payment_operation(action):
            return (True, "payment")
        if self.detect_transfer_operation(action):
            return (True, "transfer")
        if self.detect_deletion_operation(action):
            return (True, "deletion")
        return (False, "")

