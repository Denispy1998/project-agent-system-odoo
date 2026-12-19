# -*- coding: utf-8 -*-
"""Lightweight local router for the AI Project Management Ecosystem.

Matches common user intents with regex and calls the corresponding tool
directly. This bypasses the LLM (and its rate limits) for the vast majority
of requests, cutting latency from ~3s to ~50ms.

Only intents NOT matched here fall through to the CrewAI orchestrator,
which calls the LLM for reasoning tasks (reports, diagrams, ambiguous
queries).
"""
import re
from typing import Optional

from tools.jira_tools import list_jira_projects, create_jira_issue, update_jira_issue, delete_jira_issue, move_jira_issue
from tools.odoo_tools import (
    list_projects, list_tasks, list_stages,
    analyze_risks, prioritize_tasks, project_summary,
    create_project, add_task, create_stage,
    move_single_task, move_all_tasks,
    delete_task, delete_stage, delete_project,
    set_task_status,
    setup_agile_project, bulk_move_tasks, simulate_delay, scan_project_risks,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_quotes(s: str) -> str:
    return s.strip().strip("'\"").strip()

def _clean_name(s: str) -> str:
    return _strip_quotes(s)

# ---------------------------------------------------------------------------
# Regex patterns (order matters — most specific first)
# ---------------------------------------------------------------------------

# READ patterns -------------------------------------------------------------
PATTERNS = [
    # list_projects
    (re.compile(r"^\s*(list|show|display)\s+(all\s+)?projects?\s*$", re.I),
     lambda m: list_projects.func()),

    # list_tasks — "list (all) tasks" (no project → all tasks)
    (re.compile(r"^\s*(list|show|display)\s+(all\s+)?tasks?\s*$", re.I),
     lambda m: list_tasks.func(project_name="")),

    # list_tasks — "list tasks in/of/from <project>"
    (re.compile(r"^\s*(list|show|display)\s+(all\s+)?tasks?\s+(in|of|from)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: list_tasks.func(project_name=_clean_name(m.group(4)))),

    # list_stages
    (re.compile(r"^\s*(list|show|display)\s+(all\s+)?stages?\s+(in|of|from)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: list_stages.func(project_name=_clean_name(m.group(4)))),

    # analyze_risks
    (re.compile(r"^\s*(analyze|analyse|check|evaluate)\s+(the\s+)?risks?\s+"
                r"(of|for|in)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: analyze_risks.func(project_name=_clean_name(m.group(4)))),

    # prioritize_tasks
    (re.compile(r"^\s*prioriti[sz]e\s+(the\s+)?tasks?\s+(in|of|for)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: prioritize_tasks.func(project_name=_clean_name(m.group(3)))),

    # project_summary
    (re.compile(r"^\s*(summary|status|overview)\s+(of|for|in)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: project_summary.func(project_name=_clean_name(m.group(3)))),

    # WRITE patterns --------------------------------------------------------
    # create_project
    (re.compile(r"^\s*create\s+(a\s+)?(new\s+)?project\s+(called|named)\s+"
                r"[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: create_project.func(name=_clean_name(m.group(4)))),

    # add_task
    (re.compile(r"^\s*add\s+(a\s+)?task\s+(called|named)\s+[\"']?(.+?)[\"']?\s+"
                r"(in|to)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: add_task.func(
         project_name=_clean_name(m.group(5)),
         task_name=_clean_name(m.group(3)))),

    # create_stage
    (re.compile(r"^\s*create\s+(a\s+)?stage\s+(called|named)\s+[\"']?(.+?)[\"']?\s+"
                r"(in|of|to)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: create_stage.func(
         project_name=_clean_name(m.group(5)),
         stage_name=_clean_name(m.group(3)))),

    # move_all_tasks (batch) — ANTES do move_single_task
    (re.compile(r"^\s*move\s+all\s+tasks?\s+to\s+stage\s+[\"']?(.+?)[\"']?\s+"
                r"in\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: move_all_tasks.func(
         project_name=_clean_name(m.group(2)),
         target_stage_name=_clean_name(m.group(1)))),

    # set_task_status — "set task X in Y to <status>"
    (re.compile(r"^\s*set\s+task\s+[\"']?(.+?)[\"']?\s+(in|of|from)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s+to\s+"
                r"[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: set_task_status.func(
         project_name=_clean_name(m.group(3)),
         task_name=_clean_name(m.group(1)),
         new_status=_clean_name(m.group(4)))),

    # set_task_status — "mark task X as <status> in Y"
    (re.compile(r"^\s*mark\s+task\s+[\"']?(.+?)[\"']?\s+as\s+"
                r"[\"']?(.+?)[\"']?\s+(in|of|from)\s+"
                r"(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: set_task_status.func(
         project_name=_clean_name(m.group(4)),
         task_name=_clean_name(m.group(1)),
         new_status=_clean_name(m.group(2)))),

    # move_single_task
    (re.compile(r"^\s*move\s+(the\s+)?task\s+[\"']?(.+?)[\"']?\s+"
                r"to\s+stage\s+[\"']?(.+?)[\"']?\s+"
                r"(in|of)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: move_single_task.func(
         project_name=_clean_name(m.group(5)),
         task_name=_clean_name(m.group(2)),
         target_stage_name=_clean_name(m.group(3)))),

    # delete_task
    (re.compile(r"^\s*delete\s+(the\s+)?task\s+[\"']?(.+?)[\"']?\s+"
                r"(from|in|of)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: delete_task.func(
         project_name=_clean_name(m.group(4)),
         task_name=_clean_name(m.group(2)))),

    # delete_stage
    (re.compile(r"^\s*delete\s+(the\s+)?stage\s+[\"']?(.+?)[\"']?\s+"
                r"(from|in|of)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: delete_stage.func(
         project_name=_clean_name(m.group(4)),
         stage_name=_clean_name(m.group(2)))),

    # delete_project
    (re.compile(r"^\s*delete\s+(the\s+)?project\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: delete_project.func(project_name=_clean_name(m.group(2)))),

    # create_project — forma curta "create project X" (sem called/named)
    (re.compile(r"^\s*create\s+(a\s+)?(new\s+)?project\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: create_project.func(name=_clean_name(m.group(3)))),

    # add_task — forma curta "add task X to project Y"
    (re.compile(r"^\s*add\s+(a\s+)?task\s+[\"']?(.+?)[\"']?\s+(in|to)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: add_task.func(
         project_name=_clean_name(m.group(4)),
         task_name=_clean_name(m.group(2)))),

    # create_stage — forma curta "create stage X in project Y"
    (re.compile(r"^\s*create\s+(a\s+)?stage\s+[\"']?(.+?)[\"']?\s+(in|of|to)\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: create_stage.func(
         project_name=_clean_name(m.group(4)),
         stage_name=_clean_name(m.group(2)))),

    # MACROS (v3.0.0) ------------------------------------------------------
    (re.compile(r"^\s*create\s+agile\s+project\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: setup_agile_project.func(project_name=_clean_name(m.group(1)))),

    (re.compile(r"^\s*move\s+all\s+tasks\s+from\s+[\"']?(.+?)[\"']?\s+to\s+[\"']?(.+?)[\"']?\s+in\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: bulk_move_tasks.func(
         project_name=_clean_name(m.group(3)),
         from_stage=_clean_name(m.group(1)),
         to_stage=_clean_name(m.group(2)))),

    (re.compile(r"^\s*simulate\s+(a\s+)?delay\s+of\s+(\d+)\s+days\s+for\s+task\s+[\"']?(.+?)[\"']?\s+in\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: simulate_delay.func(
         project_name=_clean_name(m.group(4)),
         task_name=_clean_name(m.group(3)),
         delay_days=int(m.group(2)))),

    (re.compile(r"^\s*scan\s+(for\s+)?risks?\s+in\s+(?:project\s+)?[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: scan_project_risks.func(project_name=_clean_name(m.group(2)))),

    # JIRA MACROS ----------------------------------------------------------
    (re.compile(r"^\s*(list|show|display)\s+(all\s+)?jira\s+projects?\s*$", re.I),
     lambda m: list_jira_projects.func()),

    (re.compile(r"^\s*create\s+jira\s+(task|issue)\s+[\"']?(.+?)[\"']?\s+in\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: create_jira_issue.func(
         project_key=_clean_name(m.group(3)),
         summary=_clean_name(m.group(2)))),

    (re.compile(r"^\s*update\s+jira\s+(task|issue)\s+[\"']?(.+?)[\"']?\s+(title|summary)\s+to\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: update_jira_issue.func(
         issue_key=_clean_name(m.group(2)),
         summary=_clean_name(m.group(4)))),

    (re.compile(r"^\s*delete\s+jira\s+(task|issue)\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: delete_jira_issue.func(issue_key=_clean_name(m.group(2)))),

    (re.compile(r"^\s*move\s+jira\s+(task|issue)\s+[\"']?(.+?)[\"']?\s+to\s+[\"']?(.+?)[\"']?\s*$", re.I),
     lambda m: move_jira_issue.func(
         issue_key=_clean_name(m.group(2)),
         target_status=_clean_name(m.group(3)))),
]


def try_route(message: str, allowed_tools: list = None) -> Optional[str]:
    """Try to match the message with a local regex pattern."""
    if not message:
        return None
    for pattern, handler in PATTERNS:
        m = pattern.match(message)
        if m:
            # Extrair nome da tool a partir da lambda
            tool_name = None
            if hasattr(handler, '__code__'):
                for name in handler.__code__.co_names:
                    if name != 'func' and not name.startswith('_'):
                        tool_name = name
                        break
            
            # Bloquear se a tool não estiver autorizada
            if allowed_tools is not None:  # None = unrestricted; [] = block all
                norm_allowed = [t.replace('mcp_', '') for t in allowed_tools]
                norm_tool = tool_name.replace('mcp_', '') if tool_name else None
                if norm_tool not in norm_allowed:
                    continue  # Ignora esta tool e passa para o LLM

            try:
                return handler(m)
            except Exception as e:
                return f"ERROR: {type(e).__name__}: {e}"
    return None
