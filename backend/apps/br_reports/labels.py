# ruff: noqa: E501
"""br_reports: Bangla wording of the stages and kinds that the printed reports show (rule 10: BR papers are Bangla).
The models' own labels are English; a code with no entry here falls back to that label."""

from __future__ import annotations

from typing import Any

BN = {
    # draft, waiting, done
    "DRAFT": "খসড়া", "SUBMITTED": "অনুমোদনের অপেক্ষায়", "WAITING": "অনুমোদনের অপেক্ষায়", "PENDING_APPROVAL": "অনুমোদনের অপেক্ষায়",
    "APPROVED": "অনুমোদিত", "LOCKED": "লক", "POSTED": "সম্পন্ন", "REJECTED": "প্রত্যাখ্যাত", "CANCELLED": "বাতিল", "EXPIRED": "মেয়াদোত্তীর্ণ",
    "COMPLETED": "সম্পন্ন", "PARTIALLY_ISSUED": "আংশিক ইস্যু", "COUNTING": "গণনা চলছে", "WRITTEN_OFF": "বাতিল (খাতা থেকে বাদ)",
    # transfer
    "ORDERED": "আদেশ হয়েছে", "WAITING_DISPATCH": "প্রেরণের অপেক্ষায়", "IN_TRANSIT": "পথে", "INSPECTION": "পরিদর্শনাধীন",
    "RECEIVED": "গৃহীত", "SHORTAGE": "গৃহীত, ঘাটতি", "RETURNED": "ফেরত পাঠানো", "CLOSED": "বন্ধ",
    # receipt kinds
    "AGAINST_PR": "ক্রয় চাহিদা অনুযায়ী", "PROJECT": "প্রকল্প থেকে", "CONTRACT": "চুক্তি থেকে", "SECTION_REHAB": "সেকশন পুনর্বাসন থেকে",
    "RECOVERED": "কাজের পর উদ্ধার", "DIRECT": "সরাসরি স্টক ইন",
}  # fmt: skip


def bn(code: Any, fallback: str = "") -> str:
    return BN.get(str(code), fallback or str(code))
