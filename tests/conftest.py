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
import pytest

# Set INTEGRATION_TEST environment variable at module load time so it is set
# before pytest imports any test modules (such as tests/integration/test_agent.py).
os.environ["INTEGRATION_TEST"] = "TRUE"

@pytest.fixture(scope="session", autouse=True)
def force_integration_test_env():
    """Ensure integration test flag is set throughout the test session."""
    os.environ["INTEGRATION_TEST"] = "TRUE"
    yield
