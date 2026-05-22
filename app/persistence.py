# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import re

from google.adk.agents import Context


def save_state_to_md(state_key: str, subdir: str, filename: str):
    """Factory that returns an async after_agent_callback to save a state value
    to a markdown file under <project_root>/out/<subdir>/<filename> with outer fences stripped.
    """
    async def after_agent_callback(callback_context: Context) -> None:
        state_val = callback_context.state.get(state_key)
        if not state_val:
            return

        content = str(state_val).strip()

        # Regular expression to match outer markdown code blocks (e.g. ```markdown ... ```)
        # We only strip the outer fences, not inner ones.
        match = re.match(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n```$", content, re.DOTALL)
        if match:
            content_stripped = match.group(1).strip()
        else:
            # Fallback if no newline after the opening fence or simple fence
            if content.startswith("```") and content.endswith("```"):
                # Remove starting fence up to first newline (or just 3 backticks)
                first_fence_end = content.find("\n")
                if first_fence_end != -1:
                    content_stripped = content[first_fence_end + 1:]
                else:
                    content_stripped = content[3:]
                # Remove ending 3 backticks
                if content_stripped.endswith("```"):
                    content_stripped = content_stripped[:-3]
                content_stripped = content_stripped.strip()
            else:
                content_stripped = content

        # Resolve output path
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out_dir = os.path.join(project_root, "out", subdir)
        os.makedirs(out_dir, exist_ok=True)
        filepath = os.path.join(out_dir, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content_stripped)

    return after_agent_callback
