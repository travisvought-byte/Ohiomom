"""High Ground: Ohio Cannabis Summit promo card (owner direction, November 28, 2026).

Owner direction: advertise High Ground on every site and page where it fits, until the event ends. This card
holds only the confirmed basics and links to the event page on OhioWeed. It is self-contained (fixed colors that
pass contrast in light and dark mode, real text, a 44px link target). It leaves the page on its own: a one-line
script removes it from every page once the event is over (January 18, 2027). The build output does not depend on
the date, so a drift check stays green after the event; once it is over, delete the card's entries below and
rebuild. A rebuild replaces the card between its markers instead of adding a second one.
"""
import datetime
import re

SUMMIT_URL = 'https://ohioweed.org/summit.html'
SUMMIT_ENDS = datetime.date(2027, 1, 18)
OPEN, CLOSE = '<!--summit-->', '<!--/summit-->'
_OLD = re.compile(re.escape(OPEN) + '.*?' + re.escape(CLOSE), re.S)
_GONE = ('<script>(function(){if(Date.now()>=Date.parse("2027-01-18T05:00:00Z"))'
         'document.querySelectorAll("[data-summit]").forEach(function(e){e.remove()})})();</script>')


def card(eyebrow, angle, track='summit:card', style=''):
    """The card: what it is, when and where, who it is for (the site's angle), and the RSVP link."""
    return (OPEN +
            '<section class="summit-promo" data-summit aria-labelledby="summit-promo-title" '
            'style="box-sizing:border-box;max-width:1100px;margin:18px auto;padding:16px 18px;background:#f3f8e6;'
            'color:#16221e;border:2px solid #335947;border-radius:12px;font:400 1rem/1.5 system-ui,-apple-system,\'Segoe UI\',sans-serif;'
            'text-align:left' + (';' + style if style else '') + '">'
            f'<p style="margin:0 0 4px;font-weight:700;color:#2b4d3c">{eyebrow}</p>'
            '<h2 id="summit-promo-title" style="margin:0 0 6px;color:#16221e;font-size:1.35rem;line-height:1.25">'
            'High Ground: Ohio Cannabis Summit</h2>'
            '<p style="margin:0 0 6px;font-weight:700;color:#2b4d3c">A Cannabis Community Event</p>'
            '<p style="margin:0 0 6px;color:#16221e"><strong>Saturday and Sunday, January 16–17, 2027, 11 AM to 5 PM</strong> · '
            'Crowne Plaza Columbus North-Worthington, Columbus, Ohio. Presented by Veteran Home Guardians with <a href="https://travisvought.com/" style="color:#1d4a37;text-decoration:underline">Travis Vought</a>, registered Libertarian.</p><p style="margin:0 0 8px;padding:6px 10px;border-left:4px solid #b8860b;background:#fff8e1;color:#16221e;font-weight:700;font-size:1.08rem"><span aria-hidden="true" style="color:#8a6400">★ </span>Same weekend, same hotel as the Libertarian Party of Ohio summit. All political affiliations welcome.</p>'
            f'<p style="margin:0 0 6px;color:#16221e">{angle}</p>'
            '<p style="margin:0 0 12px;color:#16221e">RSVP to hold your spot. Free with a veteran ID or medical cannabis patient card, and for kids with an adult. Everyone else: $10 a day, or $5 if that is what you can do. Limited to 500 a day for now, free and paid together, so everyone RSVPs. Family-friendly. '
            '56 community exhibitor tables and a silent auction.</p>'
            f'<a href="{SUMMIT_URL}" data-track="{track}" style="display:inline-flex;align-items:center;min-height:44px;'
            'padding:0 18px;border-radius:8px;background:#1d4a37;color:#fff;font-weight:700;text-decoration:underline">'
            'RSVP for High Ground</a></section>' + _GONE + CLOSE)


def place(html, snippet, after=None, before=None):
    """Put the card right after the first match of `after` (a regex) or before the first match of `before`."""
    html = _OLD.sub('', html)
    if after:
        m = re.search(after, html)
        if not m:
            raise SystemExit(f'summit card: no place to put it ({after})')
        return html[:m.end()] + snippet + html[m.end():]
    m = re.search(before, html)
    if not m:
        raise SystemExit(f'summit card: no place to put it ({before})')
    return html[:m.start()] + snippet + html[m.start():]


# Yoga Mom Talk's front page shows it under the hero, angled to moms bringing their kids (scripts/ymt_build.py).
MOMS = card('Free family-friendly event · Columbus, Ohio',
            'Moms, bring the kids: children are welcome with a parent or guardian. Two days of cannabis education for moms and '
            'families, veterans, people with disabilities, patients and the cannabis community: learning, community education, '
            'record sealing and expungement, and healing.',
            track='ymt:summit', style='margin:24px 0 0')
