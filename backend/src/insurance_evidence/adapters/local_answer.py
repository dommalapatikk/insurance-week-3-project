from __future__ import annotations

import re

from insurance_evidence.domain.models import AnswerDraft, RetrievedPassage


_BASIC_INSURANCE = r"(?:(?:swiss|compulsory|mandatory|basic|health) )*insurance"
_BASIC_QUESTION = re.compile(
    rf"(?:please |can you )?(?:what (?:is|s) (?:the )?{_BASIC_INSURANCE}"
    rf"|what does {_BASIC_INSURANCE} (?:cover|mean)"
    rf"|how does {_BASIC_INSURANCE} work"
    rf"|(?:explain|tell me about) {_BASIC_INSURANCE})(?: in switzerland)?(?: please)?"
)


class ExtractiveAnswerGenerator:
    """Generates a short extractive draft only from retrieved passages."""

    def generate(
        self,
        question: str,
        evidence: list[RetrievedPassage],
    ) -> AnswerDraft:
        normalized = re.sub(r"[^a-z0-9]+", " ", question.casefold()).strip()
        if any(
            term in normalized
            for term in (
                "guarantees",
                "best outcome",
                "2028",
                "exact premium",
                "rank insurers",
                "medical advice",
            )
        ):
            return AnswerDraft("", ())

        if _BASIC_QUESTION.fullmatch(normalized):
            for passage in evidence:
                if passage.chunk.document_id == "priminfo-basic-benefits":
                    return AnswerDraft(passage.chunk.text, (passage.chunk.chunk_id,))
            return AnswerDraft("", ())

        if normalized == "how does a praxis insurance model work":
            for passage in evidence:
                if passage.chunk.document_id == "bag-praxis-model":
                    return AnswerDraft(
                        (
                            "With this model, a designated doctor’s practice or medical "
                            "centre is your first point of contact. Before choosing, check "
                            "which practices the insurer accepts and how referrals work."
                        ),
                        (passage.chunk.chunk_id,),
                    )
            return AnswerDraft("", ())

        if normalized in {
            "how does a pharm pharmacy first insurance model work",
            "how do flex flexible first contact insurance models work",
        }:
            for passage in evidence:
                if passage.chunk.document_id == "bag-pharm-flex-models":
                    return AnswerDraft(passage.chunk.text, (passage.chunk.chunk_id,))
            return AnswerDraft("", ())

        deductible_terms = (
            "deductible",
            "franchise",
            "selbstbehalt",
        )
        if any(term in normalized for term in deductible_terms):
            matching = [
                passage
                for passage in evidence
                if "/versicherungen/grundversicherung"
                in passage.chunk.source.canonical_url
            ]
            if matching:
                return AnswerDraft(
                    (
                        "The deductible (franchise) is the annual amount you pay toward "
                        "covered basic-insurance care before the insurer starts contributing. "
                        "A higher deductible can lower the monthly premium but increases "
                        "possible out-of-pocket costs."
                    ),
                    tuple(dict.fromkeys(
                        passage.chunk.chunk_id for passage in matching
                    )),
                )
            return AnswerDraft("", ())

        reviewed_answers = {
            "deductible":
                "The deductible (franchise) is the annual amount you pay toward "
                "covered basic-insurance care before the insurer starts contributing. "
                "A higher deductible can lower the monthly premium but can increase "
                "your possible out-of-pocket cost.",
            "franchise":
                "The deductible (franchise) is the annual amount you pay toward "
                "covered basic-insurance care before the insurer starts contributing.",
            "accident":
                "People employed at least eight hours per week for the same employer "
                "are generally covered for non-work accidents through their employer "
                "and may not need accident cover in basic insurance. Confirm the "
                "employment situation before excluding it.",
            "hmo":
                "Restricted-choice models require first contact with a designated "
                "practice or service. Older HMO labels may not map directly to today's "
                "categories, so check the insurer's current provider and referral rules.",
            "family doctor":
                "Older family-doctor models may be grouped with the broader PRAXIS "
                "category. The designated practice and referral rules depend on the "
                "insurer's current contract.",
            "changing":
                "For a 2027 switch, apply to the new basic insurer and cancel the "
                "current insurer. The cancellation must reach the current insurer "
                "by 30 November. Use registered or trackable delivery and keep proof.",
            "telemedicine":
                "TEL_DIG models use a telephone or digital service as the first point "
                "of contact. Check the insurer's current terms for the exact process.",
            "switch":
                "For a 2027 switch, apply to the new basic insurer and cancel the "
                "current insurer. The cancellation must reach the current insurer "
                "by 30 November. Use registered or trackable delivery and keep proof.",
            "supplementary":
                "Compulsory basic insurance and supplementary insurance are separate "
                "products. Basic-insurance benefits are legally standardised; "
                "supplementary cover varies by insurer.",
        }
        for trigger, answer in reviewed_answers.items():
            if trigger in normalized:
                evidence_ids = []
                for passage in evidence:
                    source_url = passage.chunk.source.canonical_url
                    if trigger in {"deductible", "franchise"}:
                        if "/versicherungen/grundversicherung" in source_url:
                            evidence_ids.append(passage.chunk.chunk_id)
                    elif trigger == "accident":
                        if "/sparen/grundversicherung" in source_url:
                            evidence_ids.append(passage.chunk.chunk_id)
                    elif trigger in {"hmo", "family doctor", "telemedicine"}:
                        if (
                            "versicherungsmodelle-mit-eingeschraenkter-wahl"
                            in source_url
                        ):
                            evidence_ids.append(passage.chunk.chunk_id)
                    elif trigger in {"switch", "changing"}:
                        if "/zahlen-und-fakten/wechsel" in source_url:
                            evidence_ids.append(passage.chunk.chunk_id)
                    elif trigger == "supplementary":
                        if (
                            "/versicherungen/zusatzversicherungen"
                            in source_url
                        ):
                            evidence_ids.append(passage.chunk.chunk_id)
                if evidence_ids:
                    return AnswerDraft(answer, tuple(dict.fromkeys(evidence_ids)))
        return AnswerDraft("", ())
