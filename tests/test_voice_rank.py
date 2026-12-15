import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

os.environ["MONGO_URI"] = ""

from cogs.engagement import cog as engagement
from cogs.ranks import cog, voice_leaderboard
from cogs.ranks.commands import voice_rank_command


class VoiceRankTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.members = {}
        self.guild = SimpleNamespace(get_member=self.members.get)
        self.it = SimpleNamespace(
            guild=self.guild, response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        self.collection = MagicMock()
        self.enterContext(patch.object(voice_leaderboard, "voice_col", self.collection))
        self.enterContext(patch.object(cog, "voice_col", self.collection))

    def member(self, uid, *, bot=False):
        member = SimpleNamespace(id=uid, bot=bot, mention=f"<@{uid}>", guild=self.guild,
                                 roles=[], joined_at=None, premium_since=None)
        self.members[uid] = member
        return member

    def rows(self, documents):
        self.collection.find.return_value.sort.return_value = documents

    async def test_only_humans_start_sessions_and_earn_voice_time(self):
        ranks = cog.RankSystem(None)
        outside, inside = SimpleNamespace(channel=None), SimpleNamespace(channel=object())
        robot, human = self.member(1, bot=True), self.member(2)
        with patch.object(cog.time, "time", return_value=100):
            await ranks.on_voice_state_update(robot, outside, inside)
            await ranks.on_voice_state_update(human, outside, inside)
        self.assertEqual(ranks.voice_sessions, {"2": 100})
        with patch.object(cog.time, "time", return_value=160):
            await ranks.on_voice_state_update(robot, inside, outside)
            await ranks.on_voice_state_update(human, inside, outside)
        self.collection.find_one.assert_called_once_with({"_id": "2"})
        self.collection.update_one.assert_called_once()
        self.assertEqual(self.collection.update_one.call_args.args[0], {"_id": "2"})
        self.assertEqual(ranks.voice_sessions, {})

    async def test_historical_bots_do_not_use_positions_in_any_period(self):
        self.member(1, bot=True)
        self.member(2)
        self.member(4)
        for period, key in (("global", None), ("daily", "day"), ("weekly", "week"), ("monthly", "month")):
            with self.subTest(period=period):
                field = "time" if not key else f"stats_{period}.value"
                query = {} if not key else {f"stats_{period}.key": "current"}
                self.rows([{"_id": str(uid), "time": seconds, f"stats_{period}": {"value": seconds}}
                           for uid, seconds in [(1, 9000), (2, 3660), (3, 3600), (4, 120)]])
                choice = SimpleNamespace(value=period, name=period) if key else None
                with patch.object(voice_rank_command, "get_brt_keys", return_value={key: "current"}):
                    await voice_rank_command.execute(None, self.it, choice)
                self.collection.find.assert_called_with(query, {field: 1})
                self.collection.find.return_value.sort.assert_called_with(field, -1)
                message = self.it.followup.send.call_args.kwargs
                self.assertEqual(message["embed"].description, "**1.** <@2> — `1h 1m`\n**2.** <@4> — `0h 2m`")
                self.assertFalse(message["allowed_mentions"].users)

    async def test_first_batch_of_bots_cannot_hide_human_top_ten(self):
        for uid in range(1, 62):
            self.member(uid, bot=uid <= 50)
        self.rows([{"_id": str(uid), "time": 500 - uid} for uid in self.members])
        await voice_rank_command.execute(None, self.it)
        lines = self.it.followup.send.call_args.kwargs["embed"].description.splitlines()
        self.assertEqual(len(lines), 10)
        self.assertIn("**1.** <@51>", lines[0])
        self.assertIn("**10.** <@60>", lines[-1])

    async def test_no_human_score_has_no_leader(self):
        self.member(1, bot=True)
        self.member(2)
        self.rows([{"_id": "1", "time": 600}, {"_id": "2", "time": 0}])
        self.assertIsNone(await voice_leaderboard.top_voice(self.guild))
        await voice_rank_command.execute(None, self.it)
        self.assertIn("Nenhum membro", self.it.followup.send.call_args.kwargs["embed"].description)

    async def test_admin_voice_panel_names_the_first_human(self):
        self.member(1, bot=True)
        self.member(2)
        self.rows([{"_id": "1", "time": 7200}, {"_id": "2", "time": 3600}])
        self.guild.members, self.guild.voice_channels, self.guild.member_count = [], [], 2
        panel = cog.AdminDashboardView(None, cog.RankSystem(None), 2)
        self.it.edit_original_response = AsyncMock()
        with patch.object(cog, "msg_col"), patch.object(cog, "event_col"):
            await panel.voice_stats.callback(self.it)
        fields = self.it.edit_original_response.call_args.kwargs["embed"].fields
        leader = next(f.value for f in fields if "Top Global Voz" in f.name)
        self.assertIn("<@2>", leader)
        self.assertIn("1h 0m", leader)

    async def test_userinfo_awards_top_voice_to_first_human(self):
        robot, human = self.member(1, bot=True), self.member(2)
        self.rows([{"_id": "1", "time": 7200}, {"_id": "2", "time": 3600}])
        panel = SimpleNamespace(badges_cache={})
        with patch.object(engagement, "msg_col") as chat:
            chat.find_one.return_value = None
            self.assertNotIn("Top #1 Voz", await engagement.Engagement.get_badges(panel, robot))
            self.assertIn("Top #1 Voz", await engagement.Engagement.get_badges(panel, human))
