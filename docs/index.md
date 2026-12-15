
# Title: What guest reviews reveal about low-rated Boston Airbnbs

**Guest reviews that mention problems like dirt, peeling paint or disrepair are a strong sign that a Boston Airbnb listing is rated below 4.5 stars: using review text alone, we picked out 31 of 36 low-rated listings that were new in September 2026.**

## What we did

We looked at about 3,500 Boston Airbnb listings from June 2026 and taught a computer model which words in guest reviews tend to appear for listings rated below 4.5 stars. We then tested it on 253 listings that first appeared in September, which the model had never seen.

- It found **31 of the 36** low-rated listings.
- It also flagged 40 listings that were actually rated 4.5 or higher, so a flag means "worth checking", not "definitely low-rated".
- Guessing at random would do far worse: only about 1 in 7 listings is low-rated.

## Which words matter

![Bar chart comparing how often words appear in reviews of low-rated and high-rated listings](figures/review_words.png)

Reviews of low-rated listings are about four times as likely to say "disgusting" or "peeling" (red bars). Reviews of high-rated listings much more often say "immaculate" or "spotlessly" (blue bars).

## What this means for hosts

Your guests' reviews already tell you what's dragging your rating down. Complaints about cleanliness and repairs, such as peeling paint, dripping taps or general disrepair, are the clearest warning signs. Reading recent reviews for these words and fixing the problems they point to is a practical first step.

This shows which problems go with low ratings; it doesn't prove that fixing them will raise a rating.

## Limit

This covers Boston listings on Airbnb in 2026 that already had reviews and a rating, because the reviews and the rating come from the same guest stays, it spots listings that are already rated low; it doesn't predict future ratings, and it says nothing about brand-new listings with no reviews yet.

## Credits

- **Team:** Rohan ([@rohannes220](https://github.com/rohannes220)), Smith ([@smithelie](https://github.com/smithelie)), Hritvik ([@Hritvikk23](https://github.com/Hritvikk23))
- **Data:** [Inside Airbnb](https://insideairbnb.com), Boston snapshots of 15 June and 19 September 2026, used under the [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/) licence.
- **Full report:** [methods, data checks and detailed results](https://github.com/rohannes220/Airbnb_Project/blob/master/reports/baseline.md)