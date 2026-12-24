#!/usr/bin/env python3
"""Tests for skills/value-check/value.py, with GitHub stubbed."""
import datetime as dt
import importlib.util
import json
import pathlib
import tempfile
import unittest

path = pathlib.Path(__file__).parent.parent / "skills/value-check/value.py"
spec = importlib.util.spec_from_file_location("value", path)
value = importlib.util.module_from_spec(spec)
spec.loader.exec_module(value)

REPO = "owner/app"
TODAY = dt.date(2026, 1, 25)


def item(id, n=None, **more):
    return {"id": id, "data": {"title": id, "stage": "Now", "done": False,
                               "issue": f"https://github.com/Owner/App/issues/{n}" if n else "", **more}}


def child(n, closed=None, reason="completed"):
    return {"title": f"Child {n}", "html_url": f"https://github.com/{REPO}/issues/{n}",
            "state": "closed" if closed else "open", "state_reason": reason if closed else None, "closed_at": closed}


def shipped(at):
    return {"event": "labeled", "label": {"name": "stage: shipped"}, "created_at": at}


class GitHub:
    def __init__(self, children=None, events=None, user="Owner"):
        self.children, self.events, self.user, self.asked = children or {}, events or {}, user, []

    def __call__(self, url):
        self.asked.append(url)
        path, _, query = url.partition("?")
        parts = path.split("/")
        n = int(parts[4])
        if len(parts) == 5:
            return {"user": {"login": self.user}}
        rows = (self.children if parts[5] == "sub_issues" else self.events).get(n, [])
        page = int(query.split("page=")[-1])
        return rows[(page - 1) * 100:page * 100]


def due(items, github, today=TODAY, **more):
    return value.due(items, REPO, "owner", today, get=github, **more)


class Due(unittest.TestCase):
    def test_parent_counts_from_its_last_child_not_its_own_label(self):
        gh = GitHub({1: [child(2, "2026-01-02T10:00:00Z"), child(3, "2026-01-08T10:00:00Z")]},
                    {1: [shipped("2026-01-24T10:00:00Z")]})
        got = due([item("a", 1)], gh)["due"]
        self.assertEqual([(r["live"], r["from"], r["to"]) for r in got], [("2026-01-08", "2026-01-08", "2026-01-25")])
        self.assertEqual([p["title"] for p in got[0]["parts"]], ["Child 2", "Child 3"])

    def test_not_live_while_a_child_is_open_or_all_were_dropped(self):
        gh = GitHub({1: [child(2, "2026-01-02T10:00:00Z"), child(3)],
                     4: [child(5, "2026-01-02T10:00:00Z", "not_planned")]})
        self.assertEqual(due([item("a", 1), item("b", 4)], gh), {"due": [], "waiting": [], "failed": []})

    def test_plain_issue_counts_from_when_it_first_shipped(self):
        gh = GitHub(events={1: [shipped("2026-01-05T10:00:00Z"), shipped("2026-01-20T10:00:00Z")]})
        self.assertEqual(due([item("a", 1)], gh)["due"][0]["live"], "2026-01-05")

    def test_due_on_day_fourteen_and_not_before(self):
        gh = GitHub(events={1: [shipped("2026-01-11T10:00:00Z")]})
        self.assertEqual(len(due([item("a", 1)], gh)["due"]), 1)
        got = due([item("a", 1)], gh, today=dt.date(2026, 1, 24))
        self.assertEqual((got["due"], got["waiting"][0]["due_on"]), ([], "2026-01-25"))

    def test_dates_are_london_dates(self):
        gh = GitHub(events={1: [shipped("2026-06-01T23:30:00Z")]})
        self.assertEqual(due([item("a", 1)], gh, today=dt.date(2026, 7, 1))["due"][0]["live"], "2026-06-02")

    def test_old_items_look_back_four_weeks_at_most(self):
        gh = GitHub(events={1: [shipped("2025-10-01T10:00:00Z")]})
        self.assertEqual(due([item("a", 1)], gh)["due"][0]["from"], "2025-12-28")

    def test_marked_items_are_left_alone_until_their_second_look(self):
        gh = GitHub(events={1: [shipped("2026-01-01T10:00:00Z")]})
        self.assertEqual(due([item("a", 1, value="used"),
                              item("b", 1, value="unclear", value_again_at="2026-01-26")], gh)["due"], [])
        self.assertEqual(gh.asked, [])
        got = due([item("b", 1, value="unclear", value_again_at="2026-01-25")], gh)["due"]
        self.assertTrue(got[0]["again"])

    def test_skips_suggested_dismissed_other_repos_and_other_peoples_issues(self):
        events = {1: [shipped("2026-01-01T10:00:00Z")]}
        elsewhere = item("c")
        elsewhere["data"]["issue"] = "https://github.com/owner/other/issues/1"
        self.assertEqual(due([item("a", 1, stage="Suggested"), item("b", 1, stage="Dismissed"), elsewhere],
                             GitHub(events=events))["due"], [])
        self.assertEqual(due([item("a", 1)], GitHub(events=events, user="stranger"))["due"], [])

    def test_item_without_an_issue_uses_its_shipped_date(self):
        self.assertEqual(due([item("a", done=True, shipped_at="2026-01-03")], GitHub())["due"][0]["live"], "2026-01-03")

    def test_an_unreadable_issue_is_named_and_the_rest_carry_on(self):
        good = GitHub(events={2: [shipped("2026-01-01T10:00:00Z")]})

        def github(url):
            if "/issues/1" in url:
                raise RuntimeError("HTTP 502")
            return good(url)
        got = due([item("a", 1), item("b", 2)], github)
        self.assertEqual((got["failed"][0]["id"], got["due"][0]["id"]), ("a", "b"))

    def test_long_histories_are_read_to_the_end(self):
        gh = GitHub(events={1: [{"event": "mentioned"}] * 100 + [shipped("2026-01-05T10:00:00Z")]})
        self.assertEqual(due([item("a", 1)], gh)["due"][0]["live"], "2026-01-05")

    def test_reads_the_file_db_list_saves(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
            f.write(json.dumps({"notice": "data", **item("a", 1), "version": 3}) + "\n\n")
            f.flush()
            self.assertEqual(value.read_items(f.name)[0]["id"], "a")


class Mark(unittest.TestCase):
    def check(self, want, again_at, days, lately, app, **more):
        got = value.mark(days, lately, app, TODAY, **more)
        self.assertEqual((got["value"], got["again_at"]), (want, again_at), got["why"])

    def test_used_needs_two_days_and_a_recent_one(self):
        self.check("used", "", 2, True, 10)
        self.check("unclear", "2026-02-08", 1, True, 10)
        self.check("unclear", "2026-02-08", 4, False, 10)

    def test_unused_needs_the_app_to_have_been_open(self):
        self.check("unused", "", 0, False, 5)
        self.check("unclear", "2026-02-08", 0, False, 4)

    def test_silence_is_never_unused_when_nothing_was_recorded(self):
        self.check("unclear", "2026-02-08", 0, False, 12, blocked="recording")

    def test_nothing_to_measure_is_unclear_for_good(self):
        self.check("unclear", "", 0, False, 12, blocked="measurable")

    def test_no_occasion_yet_is_not_unused(self):
        self.check("unclear", "2026-02-08", 0, False, 12, blocked="occasion")
        self.check("used", "", 2, True, 12, blocked="occasion")

    def test_second_look_is_the_last(self):
        self.check("unclear", "", 1, True, 10, again=True)
        self.check("unclear", "", 0, False, 12, again=True, blocked="recording")


if __name__ == "__main__":
    unittest.main()
