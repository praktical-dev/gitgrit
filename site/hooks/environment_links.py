"""MkDocs hook: links stay in the environment the site is built for.

Pages and templates link to production, https://app.gitgrit.dev and
https://gitgrit.dev. A staging build sets DOCS_APP_URL and DOCS_SITE_URL, and
every link to those two then goes to staging. Only links: addresses in text
and code samples are what a reader of the real site would use.
"""

import re

APP = "https://app.gitgrit.dev"
SITE = "https://gitgrit.dev"


def on_post_page(output, page, config):
    return in_environment(output, config)


def on_post_template(output_content, template_name, config):
    return in_environment(output_content, config) if template_name.endswith(".html") else output_content


def in_environment(html, config):
    for production, here in ((APP, config["extra"]["app_url"]), (SITE, config["site_url"])):
        here = here.rstrip("/")
        if here != production:
            html = re.sub(rf'(<a\b[^>]*?\bhref="?){re.escape(production)}(?=["/?#>\s])', lambda link: link[1] + here, html)
    return html
