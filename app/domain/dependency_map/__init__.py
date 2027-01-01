"""The dependency map's guessing: when an LLM reads a project's repository
again to guess what it depends on. Pure, no I/O, no ORM.

Rules:
1. A workspace guesses on a schedule: a cron read in the schedule's own time
   zone (``app.domain.schedules.CronSchedule``), daily at 03:00 unless an
   admin changes it (``MapSchedulePreset``). Guessing can be turned off;
   then nothing guesses, not even "Guess now" (``MapGuessingOff``).
2. At a due time a project is guessed again only when the commit its
   default branch is at differs from the commit the last guess read
   (``GuessNeed``). A project never guessed, or whose last guess failed, is
   guessed. When the platform cannot say what the head is, the project is
   not guessed: an unchanged project costs nothing, and one we cannot read
   would fail anyway.
3. "Guess now" ignores rule 2 (every project is guessed again) but not the
   off switch of rule 1.
4. A guess uses the model the workspace picked (``MapModelChoice``): one of
   its LLM roles, or one model of one of its providers. The reasoning role
   until someone picks.
5. Pushes and project changes never start a guess: only the schedule and
   "Guess now" do.
"""
from app.domain.dependency_map.guess_need import GuessNeed
from app.domain.dependency_map.invalid_map_setting import InvalidMapSetting
from app.domain.dependency_map.map_guessing_off import MapGuessingOff
from app.domain.dependency_map.map_model_choice import MapModelChoice
from app.domain.dependency_map.map_schedule_preset import DEFAULT_SCHEDULE, MapSchedulePreset

__all__ = [
    "DEFAULT_SCHEDULE",
    "GuessNeed",
    "InvalidMapSetting",
    "MapGuessingOff",
    "MapModelChoice",
    "MapSchedulePreset",
]
