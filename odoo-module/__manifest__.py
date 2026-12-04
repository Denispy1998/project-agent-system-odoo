# -*- coding: utf-8 -*-
{
    'name': 'Proger - AI Project Management Ecosystem',
    'version': '19.0.4.0.0',
    'category': 'Project',
    'summary': 'Proger: multi-agent AI ecosystem for project management (Odoo 19)',
    'description': """
Proger - AI Project Management Ecosystem
========================================

Multi-Agent, Multi-Tenant, MCP-Native Copilot for Odoo 19.

Proger integrates 6 specialized AI agents directly into your project management workflows. It uses the Model Context Protocol (MCP) to securely expose 26 tools (21 Odoo + 5 Jira) through dedicated servers, ensuring strict data isolation and governance.

Key Features
------------
* **Hybrid Router:** Resolves 90% of commands locally in <0.2s, falling back to LLMs for complex tasks.
* **Multi-Tenancy:** Isolates data, tools, and agents by Company and Workspace using Odoo's native record rules.
* **Tool Governance:** Dynamic tool filtering via the BackOffice UI.
* **Telemetry:** Tracks token usage, latency, and execution status.
""",
    'author': 'Denilson Fragoso Da Silva Santos (IST-1113142)',
    'website': 'https://github.com/Denispy1998/project-agent-system-odoo',
    'license': 'LGPL-3',
    'depends': ['base', 'project', 'mail', 'website'],
    'data': [
        'security/groups.xml',
        'security/ir_rule.xml',
        'security/ir.model.access.csv',
        'views/menu.xml',
        'views/task_views.xml',
        'views/project_project_views.xml',
        'views/ai_template_views.xml',
        'views/ai_workspace_views.xml',
        'views/ai_agent_views.xml',
        'views/ai_tool_views.xml',
        'views/ai_monitorization_views.xml',
        'views/ai_menu_views.xml',
        'data/ir_cron_data.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
