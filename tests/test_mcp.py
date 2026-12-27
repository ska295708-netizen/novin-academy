import json
import tempfile
import unittest
from pathlib import Path

import novin_mcp


class TestNovinMCP(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_dir = novin_mcp.COURSES_DIR
        novin_mcp.COURSES_DIR = Path(self._tmp.name)

    def tearDown(self) -> None:
        novin_mcp.COURSES_DIR = self._orig_dir
        self._tmp.cleanup()

    def test_initialize_and_list_tools(self) -> None:
        init = novin_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "novin-academy-mcp")
        tools_resp = novin_mcp.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in tools_resp["result"]["tools"]]
        self.assertIn("speak_text", names)
        self.assertIn("course_init", names)
        self.assertIn("course_close_session", names)

    def test_course_lifecycle_via_mcp(self) -> None:
        r1 = novin_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "course_init",
                    "arguments": {
                        "course_id": "mcp-python",
                        "title": "دوره MCP پایتون",
                        "goal": "ساخت ابزار",
                    },
                },
            }
        )
        self.assertFalse(r1["result"]["isError"])

        r2 = novin_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "course_pause",
                    "arguments": {
                        "course_id": "mcp-python",
                        "mode": "assessment",
                        "attempt_id": "ex1",
                        "skill_id": "functions",
                        "prompt": "Define a function",
                        "criterion": "Uses def and return",
                    },
                },
            }
        )
        self.assertFalse(r2["result"]["isError"])

        r_bad_hint = novin_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "course_record_hint",
                    "arguments": {"course_id": "mcp-python", "level": 2},
                },
            }
        )
        self.assertTrue(r_bad_hint["result"]["isError"])

        r_switch = novin_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 13,
                "method": "tools/call",
                "params": {
                    "name": "course_switch_to_practice",
                    "arguments": {"course_id": "mcp-python"},
                },
            }
        )
        self.assertFalse(r_switch["result"]["isError"])

        r_close = novin_mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 14,
                "method": "tools/call",
                "params": {
                    "name": "course_close_session",
                    "arguments": {
                        "course_id": "mcp-python",
                        "goal": "توابع پایه",
                        "assessment": "practice",
                        "attempt_id": "ex1",
                        "skill_id": "functions",
                        "prompt": "Define a function",
                        "criterion": "Uses def and return",
                        "highest_hint": 1,
                        "level": 2,
                    },
                },
            }
        )
        self.assertFalse(r_close["result"]["isError"])
        data = json.loads(r_close["result"]["content"][0]["text"])
        self.assertEqual(data["session_number"], 1)


if __name__ == "__main__":
    unittest.main()
