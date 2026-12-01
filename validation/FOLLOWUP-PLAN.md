# Writer consistency and received-state follow-up

The first follow-up had finished its 122 archive runs, 224 Calgary draws and
175 observed-distance results before this plan. The archived rows and prior
plans are frozen. The exploratory mechanism, targeted follow-up and writer
evaluation below address distinct questions.

## Writer consistency

For a supplied candidate plaintext, its received payload and its trusted
metadata, accept only a method-8 back-encoding with the same compressed
length and at most two differing physical bits. For a source with a locked
writer, use that exact producer. For the finite writer catalogue use
default-strategy raw zlib levels 1 through 9 and the named local 7-Zip
Deflate level 5, one thread. Linux uses archived zlib 1.2.11 and p7zip 16.02.
Calgary uses zlib 1.3.1 and 7-Zip 22.01 on Windows. A single one-shot input
is used, with no flush before end of input. The ZIP wrapper is outside the
distance calculation. Record any auto-selected ZIP store as a rejection.
The scorer verifies that each claimed exact producer reproduces the
historical payload. Treat an irreproducible producer as a provenance
failure and report its results separately.

Test all 175 archived ambiguous draws, with every returned distinct nonhistorical
plaintext and one historical control per observation. Test all 720
document candidates as separate byte strings and report their 515
nonhistorical three-inspector passes as a subset. Test the complete list
of 4,240 witnessed clean-source edit pairs against the clean payload,
retaining a row per certified edit pair even if two pairs yield the same
plaintext. Report a deduplicated plaintext comparison in that cohort.
Include the 55 original clean controls and the separate Dickens midpoint
witness and control. Test all Calgary ambiguities from the four-second
sample and from the targeted continuation, with a historical control per
observation. The candidate verifier sees only candidate bytes, the
observed payload, trusted metadata and the announced writer options. The
scorer resolves the witnesses and assigns labels and digests.

Use six CPU workers for the archival cohorts and two for Calgary.
When zlib has already emitted a prefix differing in three bits, its
completed stream cannot satisfy the rule, so a prefix implementation may
stop. Its output scheduling must match the one-shot writer. Compare the
fast decisions with independent full Python recompression on all
historical controls, all passes and a fixed 1-in-47 mask-order sample of
alternatives. Keep per-candidate results, every accepted mask, all errors
and the tool versions. A rejection rate describes these supplied lists.

## Failure frontier and eligible disjoint pairs

Use all 880 archive draws and all 224 original Calgary draws, with no
selection by recovery outcome. For each received payload independently
sample 128 uniformly chosen weight-two masks disjoint from its two planted
positions, using `random.Random("disjoint-pairs-v1/" + key + "/" + trial)`.
Draw without replacement within a pair and with replacement across pairs.
Enumerate the whole eligible mask set when it has at most 2,048 elements.
Count syntax/length passes and CRC passes. Group by received state and by
payload size. For zlib syntax failures find the shortest fatal byte
prefix, excluding the zlib-only extended-HDIST rejection, and record its
proved ceiling on the eligible fraction. A causal statement will be
limited to what the deterministic prefix exclusion and sampled candidate
counts establish. The observed state contrast may also depend on layout,
file, compiler settings and observation selection.

## Prioritized decisions

Re-use the frozen draws. On the 41 matched archived encodings and 12
matched Calgary files, separately take the first 16 still-unresolved syntax
errors ordered by descending contribution to the lower endpoint,
breaking ties by archive key and trial. Allocate 20 solver wall seconds
per row, with four CPU worker processes total. Stop when these 32
classifications finish. Keep all unselected and still-unresolved
observations in the denominators. Record the potential bound change,
actual change, compressed size and failure frontier for remaining rows.
For every certified Calgary ambiguity apply the already proved
three-radius-one test with six wall seconds per center. Include any
unresolved minimum in the distance denominator.
