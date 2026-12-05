"""Jobsite document assistant: the datasheet agent's pipeline, pointed at a construction
project's documents instead of product datasheets.

Same machinery, second corpus: documents are chunked with the datasheet pipeline's
page-bounded chunker, answers are extractive sentences quoted verbatim from a retrieved
chunk (so every number in an answer is on its cited page, the guardrail's R3 by
construction), citations name the document, revision, section and page, and the assistant
refuses when the current project documents don't support an answer.

The corpus is synthetic (a fictional project, written for this demo). It is messy on
purpose: a spec with two revisions, a duplicate RFI number with conflicting statuses, a
submittal whose key value is still TBD, an RFI nobody has answered.
"""
