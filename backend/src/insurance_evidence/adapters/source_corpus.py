from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

from insurance_evidence.domain.models import Document, SourceMetadata


@dataclass(frozen=True)
class CorpusSource:
    document_id: str
    title: str
    publisher: str
    url: str
    summary: str


OFFICIAL_GUIDANCE_SOURCES = (
    CorpusSource(
        document_id="priminfo-basic-benefits",
        title="Benefits under compulsory basic insurance",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/versicherungen/grundversicherung",
        summary=(
            "Swiss basic health insurance is compulsory and helps pay for covered "
            "medical care, such as doctor visits, hospital treatment, and covered "
            "prescription medicines. Insurers provide the same basic benefits, "
            "though premiums can differ. You pay a monthly premium and usually "
            "share some costs when you receive care. The insurance model can "
            "affect whom you contact first."
        ),
    ),
    CorpusSource(
        document_id="priminfo-deductible",
        title="Basic-insurance deductible",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/versicherungen/grundversicherung",
        summary=(
            "The deductible (Franchise) is an annual amount that an insured "
            "person pays toward covered treatment before the insurer starts "
            "contributing. The deductible resets for each insurance year. "
            "Cost sharing may still apply after it is reached."
        ),
    ),
    CorpusSource(
        document_id="priminfo-deductible-tradeoff",
        title="Deductible and premium trade-off",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/sparen/grundversicherung",
        summary=(
            "A higher deductible generally lowers the monthly premium but "
            "increases the amount the insured person may have to pay before "
            "the insurer contributes. Choose only after considering possible "
            "health costs and ability to cover out-of-pocket expenses; this "
            "general trade-off is not a personal recommendation."
        ),
    ),
    CorpusSource(
        document_id="priminfo-accident-coverage",
        title="Accident coverage in basic insurance",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/sparen/grundversicherung",
        summary=(
            "Employees working at least eight hours each week for the same "
            "employer are generally covered for occupational and "
            "non-occupational accidents through employer accident insurance. "
            "The insured person should confirm their actual coverage with "
            "their employer and insurer before requesting exclusion of "
            "accident cover from basic health insurance."
        ),
    ),
    CorpusSource(
        document_id="bag-restricted-choice",
        title="Restricted-provider-choice insurance models",
        publisher="Swiss Federal Office of Public Health",
        url=(
            "https://www.bag.admin.ch/de/"
            "krankenversicherung-versicherungsmodelle-mit-eingeschraenkter-"
            "wahl-der-leistungserbringer"
        ),
        summary=(
            "The Federal Office of Public Health describes models that limit "
            "the choice of providers in exchange for potentially lower "
            "premiums. These include HMO or other first-contact models, where "
            "a model specifies the first point of contact for health "
            "questions. Categories for 2027 premiums include PRAXIS, "
            "TEL_DIG, PHARM, and FLEX. Check the insurer's current product "
            "description for exact rules."
        ),
    ),
    CorpusSource(
        document_id="bag-praxis-model",
        title="PRAXIS first-contact model",
        publisher="Swiss Federal Office of Public Health",
        url=(
            "https://www.bag.admin.ch/de/"
            "krankenversicherung-versicherungsmodelle-mit-eingeschraenkter-"
            "wahl-der-leistungserbringer"
        ),
        summary=(
            "In the PRAXIS category, the first point of contact for health "
            "questions is a designated doctor's practice, such as a family "
            "doctor or medical centre. That practice can refer the insured "
            "person to a specialist when needed. The insurer's current "
            "contract determines the specific network and referral rules."
        ),
    ),
    CorpusSource(
        document_id="bag-tel-dig-model",
        title="TEL_DIG first-contact model",
        publisher="Swiss Federal Office of Public Health",
        url=(
            "https://www.bag.admin.ch/de/"
            "krankenversicherung-versicherungsmodelle-mit-eingeschraenkter-"
            "wahl-der-leistungserbringer"
        ),
        summary=(
            "In the TEL_DIG category, the first contact is by telephone or "
            "digital service, for example a telemedicine centre or an app. "
            "The service directs the insured person to the next step under "
            "the insurer's model rules."
        ),
    ),
    CorpusSource(
        document_id="bag-pharm-flex-models",
        title="PHARM and FLEX first-contact models",
        publisher="Swiss Federal Office of Public Health",
        url=(
            "https://www.bag.admin.ch/de/"
            "krankenversicherung-versicherungsmodelle-mit-eingeschraenkter-"
            "wahl-der-leistungserbringer"
        ),
        summary=(
            "In PHARM models, the first point of contact is a partner "
            "pharmacy. FLEX models offer more than one possible first point "
            "of contact, such as a medical practice or telemedicine service. "
            "The insurer's specific product terms determine the available "
            "choices and required process."
        ),
    ),
    CorpusSource(
        document_id="priminfo-switch-deadline",
        title="Basic-insurer change deadline",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/zahlen-und-fakten/wechsel",
        summary=(
            "For a change of basic insurer, Priminfo states that cancellation "
            "of compulsory basic insurance generally must reach the current "
            "insurer by 30 November for a change effective the following "
            "1 January. Confirm the current year's official deadline and "
            "your own circumstances before acting."
        ),
    ),
    CorpusSource(
        document_id="priminfo-switch-process",
        title="Changing basic insurers",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/zahlen-und-fakten/wechsel",
        summary=(
            "To change compulsory basic insurers, apply to the new insurer "
            "and cancel the current basic policy. The cancellation must reach "
            "the current insurer by the official deadline. Priminfo recommends "
            "sending written notice by registered or trackable delivery with "
            "enough time. Supplementary insurance has different conditions."
        ),
    ),
    CorpusSource(
        document_id="priminfo-supplementary",
        title="Supplementary health insurance",
        publisher="Priminfo, Federal Office of Public Health",
        url="https://www.priminfo.admin.ch/de/versicherungen/zusatzversicherungen",
        summary=(
            "Compulsory basic health insurance and voluntary supplementary "
            "insurance are separate products. Basic-insurance benefits are "
            "defined by law, while supplementary products and their benefits "
            "vary by insurer and contract. Check the actual policy terms "
            "directly with the insurer. Ending supplementary cover can affect "
            "whether it can be obtained again later."
        ),
    ),
)


class CuratedGuidanceCorpus:
    def documents(self) -> list[Document]:
        return [self._document(source) for source in OFFICIAL_GUIDANCE_SOURCES]

    def _document(self, source: CorpusSource) -> Document:
        parsed_url = urlparse(source.url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError("source URL must use HTTPS")
        clean_summary = re.sub(r"\s+", " ", source.summary).strip()
        checksum = hashlib.sha256(
            clean_summary.encode("utf-8")
        ).hexdigest()
        return Document(
            document_id=source.document_id,
            text=clean_summary,
            source=SourceMetadata(
                title=source.title,
                publisher=source.publisher,
                canonical_url=source.url,
                language="en",
                document_type="curated_summary",
                fetched_at=date.today().isoformat(),
                reuse_status="not_checked",
                checksum=checksum,
            ),
        )
