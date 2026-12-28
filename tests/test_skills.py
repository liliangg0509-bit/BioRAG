import unittest
from unittest.mock import patch

from app.agents import assistant_tools as agent
from app.agents.skill_loader import SKILLS, load_skills


class TestSkills(unittest.IsolatedAsyncioTestCase):
    def test_discovery(self):
        for skill, names in SKILLS.items():
            for name in names:
                self.assertEqual(list(load_skills({name})), [skill])
        self.assertFalse(load_skills({"../other"}))

    async def test_combined_request(self):
        specs = [{"function": {"name": n}} for n in (
            "search_pubmed", "export_report", "search_textbooks", "analyze_data"
        )]
        with patch.object(agent, "chat", return_value={"content": "ok"}) as chat:
            result = await agent.orchestrate(
                "查文献和教材依据，导出报告", None, specs, strategy="AGENT"
            )
        self.assertEqual(result["skills"], ["textbook-qa", "pubmed-search", "report-export"])
        messages, tools, _ = chat.call_args.args
        self.assertEqual(len(tools), 3)
        self.assertNotIn("analyze_data", messages[0]["content"])
        for body in load_skills({"search_pubmed", "export_report", "search_textbooks"}).values():
            self.assertIn(body, messages[0]["content"])

    async def test_no_export_or_history_escalation(self):
        specs = [{"function": {"name": "analyze_data"}}, {"function": {"name": "export_report"}}]
        with patch.object(agent, "chat", return_value={"content": "ok"}) as chat:
            result = await agent.orchestrate(
                "统计数据，不要导出", None, specs, memory="导出报告", strategy="AGENT"
            )
        self.assertEqual(result["skills"], ["data-analysis"])
        self.assertEqual(chat.call_args.args[1], specs[:1])

    async def test_missing_tool(self):
        with patch.object(agent, "chat", return_value={"content": "ok"}):
            result = await agent.orchestrate("查文献", None, [], strategy="AGENT")
        self.assertEqual(result["skills"], [])
