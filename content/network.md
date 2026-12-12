---
title: "Network"
description: "Every wrap is a dot, linked to the wraps with the most similar numbers."
layout: network
---

## How the network is made

Every dot is a wrap of this year, and its colour is the panel in which the
person stands out most compared to the others. The size of a dot grows with
how much was found in total.

The links come from the numbers of what each person did in the open:
CC-BY journal articles, preprints, open reviews written, openly licensed
datasets, software releases, repositories with a CITATION.cff,
nanopublications, slide decks and posters, open methods, openly licensed
learning resources, Wikidata and Wikipedia edits, open files on Wikimedia
Commons, and posts on open social media. Citations are left out: they say
what others did with the work.

Each number is put on a log scale, so that 10 and 100 differ as much as 100
and 1,000, and is then compared to the same number of all other wraps (as a
z-score). Two wraps are similar when they stand out, or not, on the same
numbers: their similarity is the cosine of these two lists of compared
numbers. Every wrap is linked to its most similar wraps, as many as are
needed for a typical (median) wrap to have about three links. Thicker links
are more similar.

A number that a source could not give when the wrap was made counts as 0. As
more wraps are added, the comparisons change, and so can the links and
colours.
