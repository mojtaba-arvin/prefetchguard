"""Server-installed unguarded control component for the pinned Langflow API test."""

# isort: off
from __future__ import annotations

from lfx.custom.custom_component.component import Component
from lfx.io import HandleInput, Output
from lfx.schema import Data
# isort: on


class BypassProbeComponent(Component):
    """Deliberately unguarded control proving the counter detects a bypass."""

    display_name = "Synthetic Unguarded Bypass Probe"
    description = "CI-only negative control; never used by product flows."
    icon = "flask-conical"
    name = "SyntheticBypassProbe"

    inputs = [
        HandleInput(
            name="retriever",
            display_name="Retriever",
            input_types=["Retriever"],
            required=True,
        )
    ]

    outputs = [
        Output(
            name="result",
            display_name="Bypass Control",
            method="invoke_without_guard",
            types=["Data"],
        )
    ]

    async def invoke_without_guard(self) -> Data:
        await self.retriever.ainvoke("synthetic bypass control")
        return Data(data={"bypass_control": "executed"})
