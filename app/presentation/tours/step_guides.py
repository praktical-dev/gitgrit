"""What every tour step says, by tour and step key."""
from app.domain.tours import SETUP, TEAMMATE
from app.presentation.tours.step_guide import StepGuide
from app.presentation.tours.tour_click import TourClick
from app.presentation.tours.tour_spot import ANY_PAGE, TourSpot


def _menu(link: str, name: str) -> tuple[TourClick, ...]:
    """A page in the main menu, which a phone keeps behind a button."""
    return (
        TourClick("[data-tour=menu][role=button]", f"Open the menu, then <b>{name}</b>."),
        TourClick(f"[data-tour-link={link}]", f"Click <b>{name}</b> in the menu."),
    )


_TO_A_PROJECT = (
    *_menu("projects", "Projects"),
    TourClick("[data-tour=project-link]", "Click a project to open its page."),
)

_MENU = StepGuide(
    title="Take a look around",
    body="What each page is for.",
    way=(),
    spots=(
        TourSpot(
            ANY_PAGE,
            "[data-tour=menu]",
            "Everything is in this menu",
            "<ul>"
            "<li><b>Projects</b> are the code GitGrit checks.</li>"
            "<li><b>Standards</b> are the checks.</li>"
            "<li><b>Stacks</b> group projects into one system.</li>"
            "<li><b>Reports</b> show an auditor or a customer that your standards hold.</li>"
            "<li><b>Marketplace</b> has standards ready to use.</li>"
            "</ul>",
        ),
    ),
)

_AGENT = StepGuide(
    title="Connect your agent",
    body="Claude Code, Cursor, Codex or any agent that can run commands can use GitGrit.",
    way=(
        TourClick("[data-tour=profile-menu]", "Open your profile menu, then <b>Connect your agent</b>."),
        TourClick("[data-tour-link=connect-agent]", "Click <b>Connect your agent</b>."),
    ),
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
    way=_menu("marketplace", "Marketplace"),
    spots=(
        TourSpot(
            "marketplace_browse",
            "[data-tour=label-documentation], [data-tour^=label-]",
            "Start with one topic",
            "Standards say how your team builds software. These fit any repository. Open them.",
        ),
        TourSpot(
            "marketplace_explore",
            "[data-tour=install-standards]",
            "Install a few",
            "Tick the ones you want, then press <b>Install</b> above the list. "
            "This copies them into your workspace, where you can change them. "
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
    way=(
        TourClick("#workspace-switcher > [role=button]", "Open your workspace's menu, then <b>Settings</b>."),
        TourClick("[data-tour-link=settings]", "Click <b>Settings</b>."),
        TourClick("#section-connections > h2", "Open <b>Git Platform Connections</b>."),
    ),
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
    way=(
        *_menu("projects", "Projects"),
        TourClick("[data-tour=new-project]", "Click <b>Add Project</b>."),
    ),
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
            "You are adding a project now. Later, you get here from <b>Projects</b>, then "
            "<b>Add Project</b>.<br><br>Take a repository you know well, so you can judge the grade "
            "it gets.",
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


def _result(title: str, arrival: str = "") -> StepGuide:
    return StepGuide(
        title=title,
        body="Every checked project has one, and the reasons behind it.",
        way=_TO_A_PROJECT,
        spots=(
            TourSpot(
                "project_detail",
                "[data-overview-health]",
                title,
                f"{arrival}It is the grade of the newest commit on the main branch. Each standard that "
                "fails lowers it, and a <b>Required</b> one that fails makes it an F. No grade yet? "
                "The checks are still running: reload the page in a minute.",
            ),
            TourSpot(
                "project_detail",
                "[data-results-link]",
                "See why",
                "Click <b>See results by commit</b>. For every commit: which standards passed or failed, and a "
                "message that says what to change.",
                until="[data-project-tabs] input[data-tab=results]:checked",
            ),
            TourSpot(
                "project_detail",
                "#project-history [data-commits] > li, #project-history",
                "Every result comes with evidence",
                "Open a result to see the exact lines and files it rests on. GitGrit reads each one "
                "again at that commit, so nobody has to take the result on trust.",
            ),
            TourSpot(
                "standard_execution_detail",
                "#evidence",
                "The evidence",
                "What this result rests on. <b>Verified</b> means GitGrit read the file again at "
                "this commit and it says what the standard claims.",
            ),
        ),
    )


_WRITE = StepGuide(
    title="Write a standard of your own",
    body="It is one Python function.",
    way=(
        *_menu("standards", "Standards"),
        TourClick("[data-tour=new-standard]", "Click <b>New Standard</b>."),
    ),
    spots=(
        TourSpot(
            "create_standard",
            "[data-tour=standard-example]",
            "Start from an example",
            "Click the link to fill the page with a small standard that works: it looks for a runbook.",
        ),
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
            "GitGrit calls <code>evaluate</code> with your project."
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
            "[data-tour=standard-code]",
            "Record the evidence",
            "Add <code>evidence</code> and say what the result rests on."
            "<ul>"
            "<li><code>evidence.present(path)</code>: the file is there.</li>"
            "<li><code>evidence.absent(path)</code>: it is missing.</li>"
            "<li><code>evidence.quote(path, line)</code>: what a line says.</li>"
            "</ul>"
            "For what code cannot judge, like whether a README explains the setup, add "
            "<code>llm</code> and ask an AI model.",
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
    way=_TO_A_PROJECT,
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

_REPORT = StepGuide(
    title="Make a compliance report",
    body="It shows how your standards hold across your projects, with the evidence.",
    way=_menu("reports", "Reports"),
    spots=(
        TourSpot(
            "report_list",
            "[data-tour=new-report]",
            "Make your first report",
            "Click <b>New Report</b>. Make one report for each question you get asked, like SOC 2 or a customer's security review.",
        ),
        TourSpot(
            "create_report",
            "[data-tour=report-name]",
            "Name it after the question",
            "One report for each question you get asked, like SOC 2 or a customer's security review. "
            "For now, <b>Our baseline</b> will do.",
        ),
        TourSpot(
            "create_report",
            "[data-tour=report-standards]",
            "Pick the standards",
            "By label or one by one. A standard that gets the label later joins the report by itself.",
        ),
        TourSpot(
            "create_report",
            "[data-tour=report-projects]",
            "Pick the projects",
            "Every project, or only some. Projects you add later can join by themselves too.",
        ),
        TourSpot(
            "create_report",
            "[data-tour=report-coverage]",
            "Create the report",
            "It shows every gap with its evidence, today or on a past day. When someone asks for it, "
            "<b>Save a copy</b>: a copy never changes.",
        ),
    ),
)

_DASHBOARD = StepGuide(
    title="Read your dashboard",
    body="It answers one question: is anything wrong, and where?",
    way=_menu("dashboard", "Dashboard"),
    spots=(
        TourSpot(
            "dashboard",
            "[data-headline]",
            "Start with the headline",
            "The dashboard answers one question: is anything wrong, and where? This line says it in "
            "words."
            "<ul>"
            "<li><b>Failed</b>: a Required standard failed.</li>"
            "<li><b>Needs attention</b>: the grade is below A, or there is no score.</li>"
            "</ul>",
        ),
        TourSpot(
            "dashboard",
            "[data-gauge=health]",
            "Workspace health",
            "How many of your projects are healthy, which means graded A. Under the dial, every "
            "project is counted: failed in purple, needs attention in yellow, healthy in teal. "
            "Click a count to see which ones.",
        ),
        TourSpot(
            "dashboard",
            "[data-gauge=speed]",
            "Delivery speed",
            "How many times a week your typical project deploys. The colors go from low to elite, as "
            "DORA ranks teams. The bars add lead time, pull requests and commits checked: click a "
            "name to see what it means. It stays empty until GitGrit finds deployments.",
        ),
        TourSpot(
            "dashboard",
            "[data-gauge=fuel]",
            "AI budget left",
            "Some standards ask an AI model, and that costs money. Each model gets a budget, and "
            "this shows what is left of it, like a fuel gauge. A model with no budget cannot run.",
        ),
        TourSpot(
            "dashboard",
            "[data-warning-lights]",
            "Warning lights",
            "Dark means all is well. A light comes on, with a count, when a Required standard "
            "failed, a grade is below A, a project has no score or an AI budget is low.",
        ),
        TourSpot(
            "dashboard",
            "#where",
            "Where the lights point",
            "The projects that need you, worst first: the grade, and why. Start here when a light is "
            "on, and click a project to open it.",
        ),
        TourSpot(
            "dashboard",
            "[data-trend]",
            "Are you getting better?",
            "Healthy projects, week by week. The dashed line is all your projects, so the closer "
            "the two lines are, the better.",
        ),
        TourSpot(
            "dashboard",
            "[data-dashboard-tabs] > [role=tablist]",
            "Three more views",
            "<ul>"
            "<li><b>Delivery</b>: deployments, lead time and pull requests over 13 weeks.</li>"
            "<li><b>AI usage</b>: what each model and standard used.</li>"
            "<li><b>Stack map</b>: how your systems depend on each other, and their health.</li>"
            "</ul>"
            "Open them now if you like. The tour waits here.",
        ),
    ),
)

_SETUP_FINISH = StepGuide(
    title="One last thing",
    body="Your workspace is ready for your team.",
    way=(),
    spots=(
        TourSpot(
            ANY_PAGE,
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
    way=_menu("projects", "Projects"),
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
    way=_menu("standards", "Standards"),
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

_REPORTS = StepGuide(
    title="See your team's reports",
    body="They show how your standards hold, with the evidence.",
    way=_menu("reports", "Reports"),
    spots=(
        TourSpot(
            "report_list",
            "main h1",
            "Proof that your standards hold",
            "A report covers chosen standards on chosen projects, for an auditor, a customer or "
            "your own team. It shows every gap with its evidence, today or on a past day.",
        ),
    ),
)

_TEAMMATE_FINISH = StepGuide(
    title="That is the tour",
    body="You can take it again from your profile menu.",
    way=(),
    spots=(
        TourSpot(
            ANY_PAGE,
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
        "result": _result(
            "Your first grade",
            arrival="This is your project's page. You find it again under <b>Projects</b>.<br><br>",
        ),
        "write": _WRITE,
        "attach": _ATTACH,
        "report": _REPORT,
        "agent": _AGENT,
        "dashboard": _DASHBOARD,
        "finish": _SETUP_FINISH,
    },
    TEAMMATE.key: {
        "menu": _MENU,
        "dashboard": _DASHBOARD,
        "projects": _PROJECTS,
        "result": _result("A project's grade"),
        "library": _LIBRARY,
        "reports": _REPORTS,
        "agent": _AGENT,
        "finish": _TEAMMATE_FINISH,
    },
}
