"""Evidence in the application: recording and verifying a run's evidence
once the sandbox is done (``EvidenceCollector``), and the project
compliance report built from it (``ProjectReportBuilder``)."""
from app.application.evidence.evidence_collector import EvidenceCollector
from app.application.evidence.evidence_file import EvidenceFile
from app.application.evidence.evidence_file_content import EvidenceFileContent
from app.application.evidence.evidence_sources import EvidenceSources
from app.application.evidence.file_listings import FileListings
