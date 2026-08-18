import logging
from typing import Dict, Any, List
from dataclasses import dataclass
from datetime import datetime

from tools import ToolSelector, ToolRegistry, ToolType, ToolResult
from guardrails import SafetyGuardrails, GuardrailMonitor

logger = logging.getLogger(__name__)


@dataclass
class AgentResponse:
    query: str
    tool_used: str
    tool_reasoning: str
    answer: str
    guardrail_check: bool
    guardrail_violations: List[str]
    metadata: Dict[str, Any]
    timestamp: str
    execution_time_ms: float


class AgenticRAGEngine:
    """Main agentic RAG engine with tool selection and guardrails."""

    def __init__(self, tool_registry: ToolRegistry):
        self.tool_registry = tool_registry
        self.guardrail_monitor = GuardrailMonitor()

    def process_query(self, query: str, k: int = 5, model: str = None, history: List[Dict[str, Any]] = None) -> AgentResponse:
        import time
        start_time = time.time()

        logger.info(f"Processing query: {query[:50]}...")

        # Step 1: Input guardrails
        input_check = SafetyGuardrails.check_input(query)
        self.guardrail_monitor.log_check("input", query, input_check)

        if not input_check.passed:
            logger.warning(f"Input guardrail failed: {input_check.violations}")
            return AgentResponse(
                query=query,
                tool_used="NONE",
                tool_reasoning="Query failed input guardrails",
                answer=input_check.warning_message,
                guardrail_check=False,
                guardrail_violations=input_check.violations,
                metadata={"guardrail_failed": True},
                timestamp=datetime.now().isoformat(),
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
            )

        # Step 2: Tool selection
        selected_tool = ToolSelector.detect_tool(query)
        logger.info(f"Selected tool: {selected_tool.value}")

        # Step 3: Execute tool. `history` is caller-supplied (scoped to the
        # active conversation thread) and kept to just the last turn to bound
        # token usage/cost — see ToolSelector._build_messages / MAX_HISTORY_TURNS.
        try:
            tool_result: ToolResult = self.tool_registry.execute_tool(
                selected_tool, query, k=k, history=history or [], model=model
            )
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            tool_result = ToolResult(
                tool_used=selected_tool,
                result=f"Error executing tool: {e}",
                reasoning=str(e),
                metadata={"error": str(e)},
            )

        # Step 4: Output guardrails
        output_check = SafetyGuardrails.check_output(tool_result.result)
        self.guardrail_monitor.log_check("output", tool_result.result, output_check)

        final_answer = tool_result.result
        guardrail_passed = output_check.passed

        if not output_check.passed:
            logger.warning(f"Output guardrail failed: {output_check.violations}")
            final_answer = output_check.warning_message
            guardrail_passed = False

        execution_time = round((time.time() - start_time) * 1000, 2)

        response = AgentResponse(
            query=query,
            tool_used=selected_tool.value,
            tool_reasoning=tool_result.reasoning,
            answer=final_answer,
            guardrail_check=guardrail_passed,
            guardrail_violations=output_check.violations if not output_check.passed else [],
            metadata={
                **tool_result.metadata,
                "tool_details": {"tool": selected_tool.value, "reasoning": tool_result.reasoning},
            },
            timestamp=datetime.now().isoformat(),
            execution_time_ms=execution_time,
        )

        logger.info(f"Query processed. Tool: {selected_tool.value}, Time: {execution_time}ms")

        return response
