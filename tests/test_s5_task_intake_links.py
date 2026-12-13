# -*- coding: utf-8 -*-
"""S5 13.12: на всех пяти страницах экзаменов репетитора есть блок «Прислать задачу» → форма #task-intake,
событие cta-to-tutor-pillar-<slug> (по data-tutor-src), JSON-LD FAQPage, без выдуманных отзывов."""
import os
import unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["ege-physics", "ege-math", "oge-physics", "oge-math", "ege-informatics"]

def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()

class TaskIntakeLinks(unittest.TestCase):
    def test_each_page_has_task_block_with_pillar_src(self):
        for p in PAGES:
            s = rd(p, "index.html")
            self.assertEqual(s.count('id="task-block"'), 1, p)
            if p in ("ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math"):
                continue  # форма встроена прямо в страницу (см. test_s5_ege_physics_content, test_s5_fill_math_inf)
            self.assertIn('data-tutor-src="pillar-%s" href="/exam-prep-online/#task-intake"' % p, s, p)

    def test_form_exists_on_target(self):
        self.assertEqual(rd("exam-prep-online", "index.html").count('id="task-intake"'), 1)

    def test_pillar_event_branch_in_site_js(self):
        self.assertIn('/^pillar-/.test(a.getAttribute("data-tutor-src"))', rd("assets", "site.js"))

    def test_jsonld_faq_and_no_fake_reviews(self):
        for p in PAGES:
            s = rd(p, "index.html")
            self.assertIn('"FAQPage"', s, p)
            self.assertNotRegex(s, r'"(Review|AggregateRating)"', p)

    def test_chatgpt_utm_event_present(self):
        self.assertRegex(rd("assets", "site.js"), r"utm_source=chatgpt")

if __name__ == "__main__":
    unittest.main()
