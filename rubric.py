"""The age-rating rubric, written out so the AI model can follow it.

This mirrors the "YouTube age-rating rubric (draft)" Claude Doc. If you change
the doc, change the text here too, because this is what the model actually reads.
"""

# The six labels, from mildest to strongest. The order matters: the code uses
# each label's position to find "the highest" one.
LABELS = ["G", "PG", "M", "R13", "R16", "R18"]

# The five content areas. The keys are used in the code; the values are the
# plain names shown on screen and in the reason line.
AREAS = {
    "language": "swearing",
    "violence": "violence",
    "sexual_content": "sexual content",
    "drugs_alcohol": "drug and alcohol content",
    "scary_themes": "scary or upsetting themes",
}

RUBRIC_TEXT = """\
# YouTube age-rating rubric

The tool uses six New Zealand labels, from mildest to strongest:
G (everyone), PG (parent nearby for young children), M (better for teens and adults,
not restricted), R13 (13 and over), R16 (16 and over), R18 (18 and over).
These are guidance labels, not official New Zealand classifications.

For each of the five content areas, pick the LOWEST label whose row covers the
STRONGEST moment in the video. How often something happens matters: one mild
word is not the same as a stream of them. Something said counts the same as
something shown: a detailed spoken description of a murder can be as strong as
a picture of one. When an area sits on the line between two labels, pick the
higher one and mark it as borderline. Context (news, education, documentary)
never lowers a label.

## 1. Swearing and language (key: language)
- G: none, or very mild words. Example: "oh my gosh", "that's stupid".
- PG: mild swearing, now and then. Example: "damn" or "crap" once or twice.
- M: moderate swearing, or a single strong word in passing. Example: "bullshit" a few times; one f-word in a heated moment.
- R13: frequent strong swearing. Example: repeated f-words through a comedy rant.
- R16: very strong or crude sexual language, often and aggressively. Example: constant abuse with the strongest words.
- R18: language alone rarely reaches R18. Slurs aimed at a group are flagged for a person instead.

## 2. Violence (key: violence)
- G: cartoon or slapstick, no injury. Example: a character slips on a banana peel.
- PG: mild action with no blood or detail. Example: a sword fight in a kids' fantasy; a lion chasing a zebra in a nature show.
- M: moderate violence, some blood, not lingering. Example: a fistfight with a bloody nose; game footage with shooting.
- R13: realistic violence with injuries shown. Example: a war film scene with wounded soldiers.
- R16: graphic, bloody or drawn-out violence. Example: horror gore; a realistic stabbing in a crime drama.
- R18: extreme or cruel violence, torture, sexual violence. Example: a torture scene shown in detail.

## 3. Sexual content and nudity (key: sexual_content)
- G: everyday affection only. Example: a hug or a peck on the cheek.
- PG: brief kissing, mild innuendo. Example: a couple kisses at a wedding.
- M: sexual references, sex implied off-screen. Example: a couple goes into a bedroom and the door closes.
- R13: a brief sex scene with no explicit detail. Example: a short bedroom scene with no nudity.
- R16: sex scenes with some nudity, or frequent sexual talk. Example: a drama with a partly nude love scene.
- R18: strong sexual content. Explicit material breaks YouTube's own rules and is flagged for a person.
Anything sexual that involves a child is never rated: flag it as child_safety.

## 4. Drugs and alcohol (key: drugs_alcohol)
- G: none, or medicine used properly. Example: a parent gives a child cough syrup.
- PG: adults drinking in the background; drugs mentioned as harmful. Example: a family dinner with wine on the table.
- M: drinking or drunk behaviour shown; smoking; drug references. Example: a party vlog with people visibly drunk.
- R13: drug use shown without detail, or treated lightly. Example: a character smokes a joint and jokes about it.
- R16: drug use shown in detail, or made to look glamorous. Example: a music video that shows and celebrates hard drug use.
- R18: detailed drug-taking for adults. Instructions for making or using drugs are flagged for a person.

## 5. Scary or upsetting themes (key: scary_themes)
Covers horror, death, grief, abuse, discrimination, self-harm and suicide.
- G: mild worry that ends happily. Example: a lost puppy is found.
- PG: some scary moments; death mentioned gently. Example: a spooky story for kids; a pet dies.
- M: steady tension, jump scares, mature topics discussed. Example: a vlog about a parent's illness or a divorce.
- R13: disturbing themes discussed, intense horror. Example: a true-crime story about an abuse case; suicide talked about but not shown.
- R16: self-harm or suicide shown, sustained cruelty or horror. Example: a drama scene that shows a suicide attempt.
- R18: extremely disturbing content. Detailed self-harm or suicide methods are flagged for a person.

## Worked examples
- Kids' baking video; someone says "oh no!" when a cake falls -> all five G -> G.
- Travel vlog with a bar scene and one f-word -> drinking PG, language M, rest G -> M.
- Gaming stream with bloodless shooting and a few "damn"s -> violence M, language PG, rest G -> M.
- True-crime story describing a murder in detail, no images -> themes R13, violence M, rest G -> R13.
- Horror short with gore and constant swearing -> violence R16, language R13, themes R16 -> R16.

## When a person should decide instead (review flags)
Always flag for a person:
- real_world_violence: real-world violence, death or accidents, such as news clips or phone footage.
- self_harm: self-harm or suicide content above PG.
- child_safety: anything that may involve a child in a sexual or harmful way.
- hate_or_extremism: slurs, hate speech or extremist material.
- may_break_rules: content that may break YouTube's own rules or the law.
Flag for a person when unsure:
- unclear_audio: the captions are poor, in another language, mixed languages, or mostly song lyrics.
- satire_or_parody: sarcasm, satire or parody could flip the meaning.
- cultural_or_religious: rituals, mythology or folklore that a model trained mostly on Western videos may misread as frightening or violent.
- title_mismatch: the title, description or tags promise something the captions don't show.
- other: anything else where a wrong rating could hurt a viewer or a creator.
Also give an area low confidence whenever you are unsure of its label.
"""
