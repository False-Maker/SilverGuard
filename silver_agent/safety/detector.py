"""High-risk operation detector for Silver Agent."""

from typing import Any


class HighRiskDetector:
    """
    Detector for high-risk operations.

    Identifies various high-risk operations including:
    - Account operations (logout, account deletion)
    - Deletion operations (app uninstall, data deletion)
    - Payment operations
    - Transfer operations
    - Password operations
    - Verification code operations
    - Location/privacy operations
    
    All these operations require user confirmation.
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
            action: Action dictionary or safety check data to check.

        Returns:
            True if payment operation is detected.
        """
        payment_keywords = [
            "支付", "付款", "购买", "充值", "付费", "付钱", "花钱", "扣款", "扣费",
            "pay", "payment", "purchase", "pay for", "order", "buy", "spend", "charge", "billing",
            "订单", "下单", "购买商品", "购买物品", "打赏", "打款",
            "转账付款", "付款转账", "微信支付", "支付宝", "alipay", "wechat pay",
            "支付密码", "付款密码", "交易密码", "支付金额", "付款金额", "支付费用"
        ]
        
        # Check user prompt if available
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in payment_keywords):
            return True
        
        # Check action dictionary itself
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        # NOTE: We intentionally skip checking 'thinking' field to avoid false positives
        # from AI's descriptive language (e.g., "搜索框的位置" triggering location detection)
        
        return any(keyword in action_str for keyword in payment_keywords)

    def detect_transfer_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect transfer operations.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if transfer operation is detected.
        """
        transfer_keywords = [
            "转账", "转出", "transfer", "send money",
            "汇款", "打款", "转钱", "转款", "转账给",
            "remit", "wire transfer", "send funds", "money transfer",
            "转账到", "转给", "打给", "汇款给",
            "银行卡转账", "银行转账", "银行转款",
            "转账金额", "转出金额", "转账金额", "转账数量"
        ]
        
        # Check user prompt if available
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in transfer_keywords):
            return True
        
        # Check action dictionary itself
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in transfer_keywords)

    def detect_deletion_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect deletion operations.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if deletion operation is detected.
        """
        deletion_keywords = [
            "删除", "del", "delete", "remove", "卸载", "uninstall",
            "清除", "清空", "清理", "clear", "erase", "wipe",
            "移除", "卸载", "卸载应用", "删除应用", "删除文件",
            "删除数据", "删除记录", "删除历史", "删除缓存",
            "格式化", "format", "重置", "reset"
        ]
        
        # Check user prompt if available (from safety_check_data)
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in deletion_keywords):
            return True
        
        # Check action dictionary itself
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in deletion_keywords)
    
    def detect_verification_code_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect verification code operations (sending/receiving codes).

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if verification code operation is detected.
        """
        verification_keywords = [
            "验证码", "verification code", "verify code", "verification",
            "验证", "verify", "确认码", "确认", "confirm code",
            "短信验证码", "sms code", "验证短信", "验证码短信",
            "获取验证码", "发送验证码", "接收验证码", "输入验证码",
            "get verification code", "send verification code", "receive code"
        ]
        
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in verification_keywords):
            return True
        
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in verification_keywords)
    
    def detect_password_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect password-related operations.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if password operation is detected.
        """
        password_keywords = [
            "密码", "password", "passwd", "pwd",
            "修改密码", "更改密码", "重置密码", "忘记密码",
            "change password", "reset password", "forgot password",
            "设置密码", "密码设置", "密码修改", "密码重置",
            "支付密码", "交易密码", "pin码", "pin",
            "登录密码", "account password", "user password"
        ]
        
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in password_keywords):
            return True
        
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in password_keywords)
    
    def detect_account_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect account-related high-risk operations (logout, account deletion, etc.).

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if account operation is detected.
        """
        account_keywords = [
            "注销账户", "注销账号", "删除账户", "删除账号",
            "关闭账户", "关闭账号", "账户注销", "账号注销",
            "delete account", "close account", "cancel account", "deactivate account",
            "account deletion", "account closure", "注销", "注销登录",
            "退出登录", "登出", "logout", "sign out", "log out"
        ]
        
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in account_keywords):
            return True
        
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in account_keywords)
    
    def detect_location_operation(self, action: dict[str, Any]) -> bool:
        """
        Detect location/privacy-related operations.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            True if location operation is detected.
        """
        location_keywords = [
            "位置", "定位", "location", "gps", "位置信息",
            "开启定位", "关闭定位", "定位服务", "位置服务",
            "enable location", "disable location", "location service",
            "分享位置", "发送位置", "share location", "send location",
            "实时位置", "实时定位", "real-time location"
        ]
        
        user_prompt = action.get("user_prompt", "")
        if user_prompt and any(keyword in user_prompt.lower() for keyword in location_keywords):
            return True
        
        action_dict = action.get("action", action) if isinstance(action.get("action"), dict) else action
        action_str = str(action_dict).lower()
        
        return any(keyword in action_str for keyword in location_keywords)

    def check_high_risk(self, action: dict[str, Any]) -> tuple[bool, str]:
        """
        Check if action is high-risk.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            Tuple of (is_high_risk, risk_type).
        """
        # Check in order of priority (most critical first)
        if self.detect_account_operation(action):
            return (True, "account")
        if self.detect_deletion_operation(action):
            return (True, "deletion")
        if self.detect_payment_operation(action):
            return (True, "payment")
        if self.detect_transfer_operation(action):
            return (True, "transfer")
        if self.detect_password_operation(action):
            return (True, "password")
        if self.detect_verification_code_operation(action):
            return (True, "verification")
        if self.detect_location_operation(action):
            return (True, "location")
        return (False, "")

