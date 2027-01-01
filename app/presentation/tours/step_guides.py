"""What every tour step says, by tour and step key."""
from django.urls import reverse

from app.domain.tours import SETUP, TEAMMATE
from app.presentation.tours.step_guide import StepGuide
from app.presentation.tours.tour_spot import TourSpot


def _page(name: str, suffix: str = ""):
    return lambda project: reverse(name) + suffix


def _project(tab: str = ""):
    return lambda project: (
        reverse("project_detail", args=[project.pk]) + tab if project else reverse("project_list")
    )


_MENU = StepGuide(
    title="Take a look around",
    body="The tour starts on the dashboard.",
    link="Open the dashboard",
    url=_page("dashboard"),
    spots=(
        TourSpot(
            "dashboard",
            "[data-tour=menu]",
            "Everything is in this menu",
            "<ul>"
            "<li><b>Projects</b> are the code GitGrit checks.</li>"
            "<li><b>Standards</b> are the checks.</li>"
            "<li><b>Stacks</b> group projects into one system.</li>"
            "<li><b>Marketplace</b> has standards ready to use.</li>"
            "</ul>",
        ),
    ),
)

_AGENT = StepGuide(
    title="Connect your agent",
    body="Claude Code, Cursor, Codex or any agent that can run commands can use GitGrit.",
    link="Show me how",
    url=_page("connect_agent"),
    spots=(
        TourSpot(
            "connect_agent",
            "[data-tour=agent-steps]",
            "Put your agent to work",
            "Your agent uses GitGrit through the command line: it reads what failed, fixes it "
            "and checks again. Do all three steps: the last one tells your agent when to use it.",
        ),
    ),
)

_STANDARDS = StepGuide(
    title="Install your first standards",
    body="A standard is one check, like having a README. The Marketplace has them ready to use.",
    link="Open the Marketplace",
    url=_page("marketplace_browse"),
    spots=(
        TourSpot(
            "marketplace_browse",
            "[data-tour=pack-repo-hygiene], [data-tour^=pack-]",
            "Start with a ready-made pack",
            "Standards say how your team builds software. This pack fits any repository. Open it.",
        ),
        TourSpot(
            "marketplace_pack_detail",
            "[data-tour=install-pack]",
            "Install the pack",
            "This copies its standards into your workspace, where you can change them. "
            "Nothing runs until you attach them to a project.",
        ),
        TourSpot(
            "marketplace_standard_preview",
            "[data-tour=install-standard]",
            "Install this standard",
            "This copies it into your workspace, where you can change it. "
            "It runs once you attach it to a project.",
        ),
    ),
)

_CONNECT = StepGuide(
    title="Connect GitHub or GitLab",
    body="GitGrit reads your code through this connection. You choose the repositories.",
    link="Open Connections",
    url=_page("tenant_settings", "#section-connections"),
    spots=(
        TourSpot(
            "tenant_settings",
            "[data-tour=connect]",
            "Connect GitHub or GitLab",
            "GitGrit reads your code through this connection, and you choose the repositories it "
            "may see. If an admin of your organization has to approve it first, choose "
            "<b>Do this later</b>: the tour goes on, and comes back to this.",
        ),
        TourSpot(
            "github_app_confirm", "main h1", "Almost connected",
            "Confirm the installation to connect it to this workspace.",
        ),
        TourSpot(
            "github_app_choose", "main h1", "Almost connected",
            "Choose the organization whose repositories you want to check.",
        ),
    ),
)

_ADD_PROJECT = StepGuide(
    title="Add your first project",
    body="A project is a whole repository, or one directory in it.",
    link="Add a project",
    url=_page("add_project_select"),
    spots=(
        TourSpot(
            "add_project_select",
            "[data-tour=connections]",
            "Choose where the code is",
            "Open your connection to see its repositories.",
        ),
        TourSpot(
            "add_project_search",
            "[data-tour=repositories]",
            "Pick a repository",
            "Take one you know well, so you can judge the grade it gets.",
            until="#add-project-form:not(.hidden)",
        ),
        TourSpot(
            "add_project_search",
            "[data-tour=root-path]",
            "A whole repository, or one directory",
            "A project is what gets a grade. Leave this empty and the whole repository is one "
            "project.<br><br>In a monorepo, enter a directory, like <code>services/orders</code>. "
            "Then add the same repository again for the next directory: one repository can have "
            "many projects.",
        ),
        TourSpot(
            "add_project_search",
            "[data-tour=attach-standards]",
            "Attach the standards",
            "Only attached standards run on this project. Turn on <b>Attached</b> for each one "
            "you want. Set the ones that must never fail to <b>Required</b>.",
        ),
        TourSpot(
            "add_project_search",
            "[data-tour=add-project]",
            "Add the project",
            "GitGrit checks its newest commit now, and every push from then on.",
        ),
    ),
)


def _result(title: str) -> StepGuide:
    return StepGuide(
        title=title,
        body="Every checked project has one, and the reasons behind it.",
        link="Open the project",
        url=_project(),
        spots=(
            TourSpot(
                "project_detail",
                "[data-overview-health]",
                title,
                "It is the grade of the newest commit on the main branch. Each standard that "
                "fails lowers it, and a <b>Required</b> one that fails makes it an F. No grade yet? "
                "The checks are still running: reload the page in a minute.",
            ),
            TourSpot(
                "project_detail",
                "[data-results-link]",
                "See why",
                "For every commit: which standards passed or failed, and a message that says what "
                "to change.",
            ),
        ),
    )


_WRITE = StepGuide(
    title="Write a standard of your own",
    body="It is one Python function. Start from an example that looks for a runbook.",
    link="Open the example",
    url=_page("create_standard", "?example=runbook"),
    spots=(
        TourSpot(
            "create_standard",
            "[data-tour=standard-events]",
            "Choose when it runs",
            "<b>push</b> checks every commit. <b>pull_request</b> tells people before they merge. "
            "With none ticked, it runs only when someone presses Run.",
        ),
        TourSpot(
            "create_standard",
            "[data-tour=standard-code]",
            "The check is one function",
            "GitGrit calls <code>evaluate(project)</code>."
            "<ul>"
            "<li><code>project.list_files()</code> lists the files.</li>"
            "<li><code>project.get_file_content(path)</code> reads one.</li>"
            "<li>Return if it passed, a score from 0 to 100, and a message that says what to do.</li>"
            "</ul>"
            'The <a class="link" href="?example=runbook">runbook example</a> passes when '
            "<code>docs/runbook.md</code> exists. Change it to fit your team.",
        ),
        TourSpot(
            "create_standard",
            "[data-tour=standard-tests]",
            "Try it before you save",
            "Open <b>Tests</b>. A test case is a made-up project and the answer you expect for it.",
            until="#tab-tests:not(.hidden)",
        ),
        TourSpot(
            "create_standard",
            "#tab-tests",
            "Run the test cases",
            "Press <b>Run</b> on each. GitGrit runs your function and shows where its answer "
            "differs from the one you expect.",
        ),
        TourSpot(
            "create_standard",
            "[data-tour=standard-create]",
            "Create it",
            "It joins your workspace's standards. You can change it later, and every version is kept.",
        ),
    ),
)

_ATTACH = StepGuide(
    title="Attach your standard",
    body="Your standard is ready. It runs once it is attached to a project.",
    link="Open the project's standards",
    url=_project("#standards"),
    spots=(
        TourSpot(
            "project_detail",
            "[data-project-tabs] input[data-tab=standards]",
            "Attach your standard",
            "Open <b>Standards</b> to choose what runs on this project.",
            until="[data-project-tabs] input[data-tab=standards]:checked",
        ),
        TourSpot(
            "project_detail",
            "#project-standards",
            "Turn it on for this project",
            "Find your standard, turn on <b>Attached</b>, then press <b>Save</b>. It runs right away.",
        ),
    ),
)

_SETUP_FINISH = StepGuide(
    title="One last thing",
    body="Your workspace is ready for your team.",
    link="Open the dashboard",
    url=_page("dashboard"),
    spots=(
        TourSpot(
            "dashboard",
            "#workspace-switcher",
            "Now bring your team",
            "Invite them here, under <b>Settings</b>. Each of them gets a short tour too. "
            "To see this one again, choose <b>Take the tour</b> in your profile menu.",
        ),
    ),
)

_PROJECTS = StepGuide(
    title="See your team's projects",
    body="A project is a whole repository, or one directory in it.",
    link="Open Projects",
    url=_page("project_list"),
    spots=(
        TourSpot(
            "project_list",
            "main h1",
            "What a project is",
            "A project is what gets a grade: a whole repository or, in a monorepo, one directory. "
            "So one repository can have many projects here, each with its own standards.",
        ),
    ),
)

_LIBRARY = StepGuide(
    title="See your team's standards",
    body="They say how your team builds software.",
    link="Open Standards",
    url=_page("standard_list"),
    spots=(
        TourSpot(
            "standard_list",
            "main h1",
            "How your team builds software",
            "Each standard is a small Python function. Open one to read exactly what it checks. "
            "It runs only on the projects it is attached to.",
        ),
    ),
)

_TEAMMATE_FINISH = StepGuide(
    title="That is the tour",
    body="You can take it again from your profile menu.",
    link="Open the dashboard",
    url=_page("dashboard"),
    spots=(
        TourSpot(
            "dashboard",
            "[data-tour=profile-menu]",
            "That is the tour",
            "To see it again, choose <b>Take the tour</b> in this menu.",
        ),
    ),
)

STEP_GUIDES = {
    SETUP.key: {
        "menu": _MENU,
        "standards": _STANDARDS,
        "connect": _CONNECT,
        "project": _ADD_PROJECT,
        "result": _result("Your first grade"),
        "write": _WRITE,
        "attach": _ATTACH,
        "agent": _AGENT,
        "finish": _SETUP_FINISH,
    },
    TEAMMATE.key: {
        "menu": _MENU,
        "projects": _PROJECTS,
        "result": _result("A project's grade"),
        "library": _LIBRARY,
        "agent": _AGENT,
        "finish": _TEAMMATE_FINISH,
    },
}
