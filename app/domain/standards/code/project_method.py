from enum import StrEnum


class ProjectMethod(StrEnum):
    """Everything a standard may call on its project. The sandbox's
    ``ProjectContext`` offers exactly these (a test holds the two together)."""

    # The project's files.
    LIST_FILES = "list_files"
    GET_FILE_CONTENT = "get_file_content"
    READ_FILE_LINES = "read_file_lines"
    GET_FILE_SIZE = "get_file_size"
    GET_FILE_LAST_COMMIT_DATE = "get_file_last_commit_date"
    # The whole repository's, for a project inside a monorepo.
    LIST_REPOSITORY_FILES = "list_repository_files"
    GET_REPOSITORY_FILE_CONTENT = "get_repository_file_content"
    # What the platform knows about the repository.
    GET_LANGUAGES = "get_languages"
    GET_METADATA = "get_metadata"
    GET_TOPICS = "get_topics"
    GET_DEFAULT_BRANCH = "get_default_branch"
    GET_MEMBERS = "get_members"
    GET_CONTRIBUTORS = "get_contributors"

    @property
    def works_on_one_file(self) -> bool:
        """A standard that calls only these can be held against a file while
        it is being edited, without the rest of the repository's history."""
        return self in {
            ProjectMethod.GET_FILE_CONTENT,
            ProjectMethod.LIST_FILES,
            ProjectMethod.GET_LANGUAGES,
            ProjectMethod.GET_DEFAULT_BRANCH,
            ProjectMethod.GET_TOPICS,
            ProjectMethod.GET_METADATA,
        }
