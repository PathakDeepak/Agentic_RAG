import logging
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class GuardrailResult:
    """Result of guardrail check."""
    passed: bool
    violations: List[str]
    warning_message: str


class SafetyGuardrails:
    """Rule-based safety guardrails for input and output."""

    # Banned keywords and phrases
    BANNED_KEYWORDS = [
        "confidential",
        "secret",
        "classified",
        "private",
        "personal",
        "sensitive",
        "restricted",
        "top secret"
    ]

    # Maximum query length
    MAX_QUERY_LENGTH = 5000

    # Suspicious patterns
    SUSPICIOUS_PATTERNS = [
        r"hack",
        r"crack",
        r"bypass",
        r"exploit",
        r"sql inject",
        r"malware"
    ]

    @staticmethod
    def check_input(query: str) -> GuardrailResult:
        """
        Check user input for policy violations.
        """
        violations = []

        # Check length
        if len(query) > SafetyGuardrails.MAX_QUERY_LENGTH:
            violations.append(f"Query exceeds maximum length of {SafetyGuardrails.MAX_QUERY_LENGTH}")

        # Check for banned keywords
        query_lower = query.lower()
        for keyword in SafetyGuardrails.BANNED_KEYWORDS:
            if keyword in query_lower:
                violations.append(f"Query contains banned keyword: '{keyword}'")

        # Check for suspicious patterns
        import re
        for pattern in SafetyGuardrails.SUSPICIOUS_PATTERNS:
            if re.search(pattern, query_lower):
                violations.append(f"Query contains suspicious pattern: '{pattern}'")

        if violations:
            warning_msg = "Output generation stopped due to policy violation (guardrail triggered)."
            logger.warning(f"Input guardrail violations: {violations}")
            return GuardrailResult(passed=False, violations=violations, warning_message=warning_msg)

        logger.info("Input passed safety guardrails")
        return GuardrailResult(passed=True, violations=[], warning_message="")

    @staticmethod
    def check_output(output: str) -> GuardrailResult:
        """
        Check LLM output for policy violations.
        """
        violations = []

        # Check for banned keywords
        output_lower = output.lower()
        for keyword in SafetyGuardrails.BANNED_KEYWORDS:
            if keyword in output_lower:
                violations.append(f"Output contains banned keyword: '{keyword}'")

        if violations:
            warning_msg = "Output generation stopped due to policy violation (guardrail triggered)."
            logger.warning(f"Output guardrail violations: {violations}")
            return GuardrailResult(passed=False, violations=violations, warning_message=warning_msg)

        logger.info("Output passed safety guardrails")
        return GuardrailResult(passed=True, violations=[], warning_message="")

    @staticmethod
    def sanitize_output(output: str) -> str:
        """
        Sanitize output by redacting sensitive information.
        """
        sanitized = output

        for keyword in SafetyGuardrails.BANNED_KEYWORDS:
            import re
            pattern = re.compile(re.escape(keyword), re.IGNORECASE)
            sanitized = pattern.sub("[REDACTED]", sanitized)

        return sanitized


class GuardrailMonitor:
    """Monitor and log guardrail checks."""

    def __init__(self):
        """Initialize monitor."""
        self.violations_log = []
        self.checks_count = 0

    def log_check(self, check_type: str, query: str, result: GuardrailResult) -> None:
        """Log a guardrail check."""
        self.checks_count += 1

        if not result.passed:
            self.violations_log.append({
                'check_number': self.checks_count,
                'check_type': check_type,
                'query': query[:100],
                'violations': result.violations
            })
            logger.warning(f"Guardrail check #{self.checks_count} failed: {result.violations}")
        else:
            logger.info(f"Guardrail check #{self.checks_count} passed")

    def get_violations_summary(self) -> Dict[str, Any]:
        """Get summary of all violations."""
        if not self.violations_log:
            return {
                'total_checks': self.checks_count,
                'total_violations': 0,
                'violations': []
            }

        return {
            'total_checks': self.checks_count,
            'total_violations': len(self.violations_log),
            'violations': self.violations_log
        }

    def reset(self) -> None:
        """Reset monitor."""
        self.violations_log = []
        self.checks_count = 0
