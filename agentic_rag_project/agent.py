import logging
from typing import Dict, Any, List
from dataclasses import dataclass, asdict
from datetime import datetime

from tools import ToolSelector, ToolRegistry, ToolType, ToolResult
from guardrails import SafetyGuardrails, GuardrailMonitor, GuardrailResult

logger = logging.getLogger(__name__)


@dataclass
class AgentResponse:
    """Response from agentic Agentic_RAG system."""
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
    """Main agentic Agentic_RAG engine with tool selection and guardrails."""

    def __init__(self, tool_registry: ToolRegistry):
        """
        Initialize agentic engine.
        """
        self.tool_registry = tool_registry
        self.guardrail_monitor = GuardrailMonitor()
        self.conversation_history = []

    def process_query(self, query: str, k: int = 5) -> AgentResponse:
        """
        Process user query through agentic pipeline.

        Flow:
        1. Check input guardrails
        2. Select appropriate tool
        3. Execute tool
        4. Check output guardrails
        5. Return response
        """
        import time
        start_time = time.time()

        logger.info(f"Processing query: {query[:50]}...")

        # Step 1: Check input guardrails
        input_check = SafetyGuardrails.check_input(query)
        self.guardrail_monitor.log_check("input", query, input_check)

        if not input_check.passed:
            logger.error(f"Input guardrail failed: {input_check.violations}")
            return AgentResponse(
                query=query,
                tool_used="NONE",
                tool_reasoning="Query failed input guardrails",
                answer=input_check.warning_message,
                guardrail_check=False,
                guardrail_violations=input_check.violations,
                metadata={'guardrail_failed': True},
                timestamp=datetime.now().isoformat(),
                execution_time_ms=(time.time() - start_time) * 1000
            )

        # Step 2: Select tool
        selected_tool = ToolSelector.detect_tool(query)
        logger.info(f"Selected tool: {selected_tool.value}")

        # Step 3: Execute tool
        try:
            tool_result: ToolResult = self.tool_registry.execute_tool(selected_tool, query, k=k)
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            tool_result = ToolResult(
                tool_used=selected_tool,
                result=f"Error executing tool: {e}",
                reasoning=str(e),
                metadata={'error': str(e)}
            )

        # Step 4: Check output guardrails
        output_check = SafetyGuardrails.check_output(tool_result.result)
        self.guardrail_monitor.log_check("output", tool_result.result, output_check)

        final_answer = tool_result.result
        guardrail_passed = output_check.passed

        if not output_check.passed:
            logger.error(f"Output guardrail failed: {output_check.violations}")
            final_answer = output_check.warning_message
            guardrail_passed = False

        # Step 5: Build response
        execution_time = (time.time() - start_time) * 1000

        response = AgentResponse(
            query=query,
            tool_used=selected_tool.value,
            tool_reasoning=tool_result.reasoning,
            answer=final_answer,
            guardrail_check=guardrail_passed,
            guardrail_violations=output_check.violations if not output_check.passed else [],
            metadata={
                **tool_result.metadata,
                'tool_details': {
                    'tool': selected_tool.value,
                    'reasoning': tool_result.reasoning
                }
            },
            timestamp=datetime.now().isoformat(),
            execution_time_ms=round(execution_time, 2)
        )

        # Store in conversation history
        self.conversation_history.append(asdict(response))

        logger.info(f"Query processed successfully. Tool: {selected_tool.value}, Time: {execution_time:.2f}ms")

        return response

    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """Get conversation history."""
        return self.conversation_history

    def get_statistics(self) -> Dict[str, Any]:
        """Get agent statistics."""
        if not self.conversation_history:
            return {
                'total_queries': 0,
                'avg_execution_time_ms': 0,
                'tool_usage': {},
                'guardrail_violations': 0,
                'guardrail_monitor_summary': self.guardrail_monitor.get_violations_summary()  # ✅ ALWAYS INCLUDE
            }

        tool_usage = {}
        total_time = 0
        violations_count = 0

        for response in self.conversation_history:
            tool = response['tool_used']
            tool_usage[tool] = tool_usage.get(tool, 0) + 1
            total_time += response['execution_time_ms']

            if not response['guardrail_check']:
                violations_count += 1

        return {
            'total_queries': len(self.conversation_history),
            'avg_execution_time_ms': round(total_time / len(self.conversation_history), 2),
            'tool_usage': tool_usage,
            'guardrail_violations': violations_count,
            'guardrail_monitor_summary': self.guardrail_monitor.get_violations_summary()  # ✅ ALWAYS INCLUDE
        }

