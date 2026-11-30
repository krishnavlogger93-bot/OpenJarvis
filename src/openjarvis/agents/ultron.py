
"""ULTRON master controller for coordinating specialist agents."""

from __future__ import annotations

from typing import Dict

from openjarvis.agents._stubs import (
    AgentContext,
    AgentResult,
    BaseAgent,
)
from openjarvis.core.registry import AgentRegistry
from openjarvis.engine._stubs import InferenceEngine


@AgentRegistry.register("ultron")
class UltronAgent(BaseAgent):
    """Master controller for MAYA, MAYRA, and JARVIS."""

    agent_id = "ultron"

    def __init__(
        self,
        engine: InferenceEngine,
        model: str,
        *,
        agents: Dict[str, BaseAgent],
        **kwargs,
    ) -> None:
        super().__init__(engine, model, **kwargs)

        self._agents = {
            name.lower(): agent
            for name, agent in agents.items()
        }

        self._allowed_agents = {"maya", "mayra", "jarvis"}

        unknown = set(self._agents) - self._allowed_agents
        if unknown:
            raise ValueError(
                f"Unknown ULTRON agents: {sorted(unknown)}"
            )

    def _select_agent(self, text: str) -> str:
        lower = text.lower()

        for name in self._allowed_agents:
            if f"@{name}" in lower:
                return name

        if any(word in lower for word in (
            "code", "coding", "python", "programming",
            "debug", "technical", "github",
        )):
            return "jarvis"

        if any(word in lower for word in (
            "business", "research", "market", "export",
            "buyer", "company", "investment",
        )):
            return "mayra"

        return "maya"

    def run(
        self,
        input: str,
        context: AgentContext | None = None,
        **kwargs,
    ) -> AgentResult:
        self._emit_turn_start(input)

        lower = input.lower()
        run_all = (
            "@all" in lower
            or "sabhi agents" in lower
            or "all agents" in lower
        )

        selected = (
            [name for name in ("maya", "mayra", "jarvis")
             if name in self._agents]
            if run_all
            else [self._select_agent(input)]
        )

        results = []
        errors = []

        for name in selected:
            agent = self._agents.get(name)

            if agent is None:
                errors.append(f"{name.upper()} is not configured.")
                continue

            try:
                result = agent.run(input, context=context, **kwargs)
                results.append((name, result))
            except Exception as exc:
                errors.append(f"{name.upper()} failed: {exc}")

        if not results:
            content = "No agent could complete the request.\n"
            content += "\n".join(errors)
            final = AgentResult(
                content=content,
                metadata={"error": True, "agents": selected},
            )
        elif len(results) == 1:
            name, result = results[0]
            final = AgentResult(
                content=result.content,
                tool_results=result.tool_results,
                turns=result.turns,
                metadata={
                    **result.metadata,
                    "controller": "ultron",
                    "selected_agent": name,
                },
            )
        else:
            sections = [
                f"--- {name.upper()} ---\n{result.content}"
                for name, result in results
            ]
            if errors:
                sections.extend(errors)

            final = AgentResult(
                content="\n\n".join(sections),
                tool_results=[
                    tool
                    for _, result in results
                    for tool in result.tool_results
                ],
                turns=sum(result.turns for _, result in results),
                metadata={
                    "controller": "ultron",
                    "agents": [name for name, _ in results],
                    "errors": errors,
                },
            )

        self._emit_turn_end(
            turns=final.turns,
            agents=selected,
        )
        return final
