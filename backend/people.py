"""What kind of day each caller is having. One of each is drawn when the call starts and stays for the whole call, so the
same character is a slightly different person every time. None of it touches the rules or the difficulty, and none of it
may hint at what the player is about to say.

doing: what they were in the middle of. mood: how they come across today. mind: something small of their own.
"""
import random

DAYS = {
    "chaiwala": dict(doing=["straining a fresh pot", "counting change for a rickshaw driver", "shooing a cat off the biscuit jar", "wiping glasses"],
                     mood=["chirpy, the morning rush went well", "a bit sleepy, up since four", "in the mood to gossip"],
                     mind=["his daughter won a drawing prize", "the new stall across the road", "last night's cricket match"]),
    "pm": dict(doing=["walking between two meetings", "eating a sandwich at his desk", "typing a mail while he talks", "hiding in the stairwell for a quiet minute"],
               mood=["jumpy, three coffees in", "falsely cheerful", "tired and short with everyone"],
               mind=["leadership has asked him for a slide by evening", "his cab was late again", "his own appraisal is next month"]),
    "founder": dict(doing=["on a treadmill desk", "in a cab to an investor", "pacing on the office terrace", "between two podcasts"],
                    mood=["fired up after a good meeting", "calm in a way that is a little scary", "restless, slept four hours"],
                    mind=["a rival launched something this morning", "a book he is halfway through", "the office coffee machine he chose himself"]),
    "client": dict(doing=["at her shop counter", "having her afternoon tea", "signing cheques", "waiting for a delivery"],
                   mood=["sweet and unhurried", "excited about her new ideas", "slightly distracted by her staff"],
                   mind=["her nephew has started a design course", "a cousin's website that she admires", "the shop's anniversary sale"]),
    "it": dict(doing=["just back from his chai break", "untangling a box of cables", "eating peanuts at his desk", "on hold with a printer company"],
               mood=["slow and content", "grumbling about the third request this morning", "philosophical"],
               mind=["the printer on the second floor", "his retirement plot near Nashik", "someone who spilled coffee on a server"]),
    "rep": dict(doing=["tuning a guitar while he talks", "packing an order", "alone in the showroom", "just finished with another customer"],
                mood=["relaxed and chatty", "keen, two sales short this week", "a bit of a music snob"],
                mind=["he plays bass in a wedding band", "a shipment that came in this morning", "the string brand he swears by"]),
    "agent": dict(doing=["at a loud call centre", "on her last calls before lunch", "reading off a new script", "sharing a desk with a noisy colleague"],
                  mood=["bright, two sales already today", "tired behind the cheerful voice", "new to the job and careful"],
                  mind=["her team leader is listening in", "the bus home", "the sales contest this month"]),
    "papa": dict(doing=["reading the paper", "fixing a loose switch", "looking for his spectacles", "watching a debate on TV"],
                 mood=["gruff, his knee hurts", "in a fairly good mood, though he hides it", "quiet and watchful"],
                 mind=["the electricity bill", "an old colleague he met today", "the society meeting on Sunday"]),
    "mummy": dict(doing=["sorting the laundry", "on the balcony with her plants", "cutting vegetables", "just back from the market"],
                  mood=["warm and a little tired", "in a teasing mood", "quieter than usual"],
                  mind=["a neighbour's new sofa", "her serial, which has got silly", "her sister, who has not called back"]),
    "employee": dict(doing=["at his desk with a box of samosas for the team", "closing a spreadsheet", "in the pantry", "just out of a client call"],
                     mood=["excited and talking fast", "trying to sound humble", "nervous and jokey"],
                     mind=["his new flat's balcony", "the team lunch he is planning", "his mother, who keeps asking about work"]),
    "hoverer": dict(doing=["carrying his steel tiffin", "holding a cup of tea he has forgotten to drink", "stretching his back", "scrolling through forwards"],
                    mood=["delighted to have company", "nostalgic", "full of advice"],
                    mind=["the parking fight in his society", "a mutual fund tip", "the office in 2009"]),
    "teacher": dict(doing=["checking a pile of papers", "hunting for the good chalk", "sipping cold tea", "refilling her red pen"],
                    mood=["dry and unhurried", "tired of the day already", "sharper than usual"],
                    mind=["the photocopier that ate her notes", "a student from 2004 who is now a professor", "the noise from the corridor"]),
    "reeva": dict(doing=["painting her nails", "choosing an outfit"], mood=["bored and lovely", "amused by everything", "ice cold and smiling"], mind=["a party she may or may not go to", "someone who copied her shoes"]),
    "gunjan": dict(doing=["checking her messages"], mood=["bursting with a secret", "nervous", "trying too hard"], mind=["a new word she wants to make popular"]),
    "kuhu": dict(doing=["eating cereal"], mood=["dreamy", "very happy about nothing", "confused by the call"], mind=["whether penguins have knees"]),
    "crush": dict(doing=["half asleep after a nap", "making Maggi", "walking home with one earphone in", "sorting out a terrible playlist"],
                  mood=["playful", "a little shy today", "sleepy and dry"],
                  mind=["a flatmate who finished the milk", "a show that ended badly", "a street dog that follows them home"]),
    "friend": dict(doing=["lying on the floor", "eating chips", "pretending to study", "charging a dying phone"],
                   mood=["lazy and sarcastic", "weirdly energetic", "sulking about a lost match"],
                   mind=["his sitcom, on its tenth rewatch", "a haircut he regrets", "the friend who owes him 200 rupees"]),
    "host": dict(doing=["holding the door with one foot", "crossing names off a wet list", "balancing two menus", "trying to eat a cold samosa"],
                 mood=["polite and worn out", "running on jokes", "one complaint away from tears"],
                 mind=["he has been standing since noon", "the DJ playing the same song", "his own Christmas dinner, waiting at home"]),
    "banker": dict(doing=["stamping forms", "straightening his pens", "waiting for a slow computer", "having filter coffee"],
                   mood=["courteous and careful", "mildly pleased with himself", "in no hurry at all"],
                   mind=["the audit next week", "his morning walk group", "the branch's broken AC"]),
    "invigilator": dict(doing=["holding a stack of answer sheets", "checking his old watch", "standing very straight"],
                        mood=["stern and quiet", "weary", "almost gentle, which is worse"], mind=["how many years he has done this", "the fan that clicks in the hall"]),
    "partner": dict(doing=["sitting in the dark", "standing in the kitchen", "walking around the block"], mood=["very calm", "worn out", "precise and cold"], mind=[]),
    "recruiter": dict(doing=["with the offer letter open", "between two interviews"], mood=["polished", "friendly but guarded", "keen to close today"], mind=["a finance review this afternoon"]),
    "boss": dict(doing=["joining from his car"], mood=["easygoing", "distracted", "quietly keen"], mind=["the team is two people short"]),
    "fakecop": dict(doing=["with a wireless crackling behind him"], mood=["clipped and tired", "falsely patient", "loud"], mind=[]),
    "fakebank": dict(doing=["with a call centre humming behind her"], mood=["sugary", "brisk", "motherly"], mind=[]),
    "fakeline": dict(doing=["outdoors, with traffic behind him"], mood=["chummy", "hurried", "sorry for you"], mind=[]),
    "aai": dict(doing=["soaking pohe", "folding saris", "coming back from the temple", "making a shopping list"],
                mood=["excited", "a little dramatic", "tender"], mind=["the good crockery, which is chipped", "Baba, who is no help"]),
}


def draw(scenario, seed):
    """This call's day for everyone on it: {character: {"doing", "mood", "mind"}}. A scenario can bring its own lists, or `"today": False`."""
    own, dice = scenario.get("today", {}), random.Random(f"{seed} day")
    if own is False:
        return {}
    out = {}
    for c in scenario["cast"]:
        lists = {**DAYS.get(c["id"], {}), **own}
        out[c["id"]] = {k: dice.choice(lists[k]) for k in ("doing", "mood", "mind") if lists.get(k)}
    return {who: day for who, day in out.items() if day}
