import unittest
from collections import Counter
from types import SimpleNamespace
from quizard_concepts import ConceptPlanner, distribute_questions

def item(key,title):
    return {"key":key,"notion":title}

class QuizardPortTests(unittest.TestCase):
    def test_upstream_allocation_conserves_total(self):
        groups={"A":[SimpleNamespace(score=0)]*3,"B":[SimpleNamespace(score=0)],"C":[SimpleNamespace(score=0)]}
        for n in range(1,11):
            d=distribute_questions(n,groups)
            self.assertEqual(sum(d.values()),n)
            self.assertEqual(set(d),set(groups))
            if n>=3:self.assertTrue(all(d.values()))
    def test_priority(self):
        groups={"A":[SimpleNamespace(score=0)]*3,"B":[SimpleNamespace(score=0)]}
        self.assertEqual(distribute_questions(1,groups,["B"])["B"],1)
    def test_concept_grouping_and_variety(self):
        pools={"concepts":[item("a1","A"),item("a2"," a "),item("b","B"),item("c","C")]}
        planner=ConceptPlanner(pools,{"concepts":3})
        attempted=Counter();used=Counter();chosen=[]
        for _ in range(3):
            i=planner.pick("concepts",attempted,used,lambda x:0)
            attempted["concepts",i["key"]]+=1;used[i["key"]]+=1
            chosen.append(i["notion"].strip().lower())
        self.assertEqual(set(chosen),{"a","b","c"})
    def test_no_cross_orientation(self):
        planner=ConceptPlanner({"concepts":[item("a","A")],"calcul":[item("b","B")]},{"concepts":5,"calcul":5})
        self.assertEqual(planner.pick("calcul",Counter(),Counter(),lambda x:0)["key"],"b")
    def test_rejections_do_not_block_other_concepts(self):
        planner=ConceptPlanner({"concepts":[item("a","A"),item("b","B")]},{"concepts":1})
        picks=[planner.pick("concepts",Counter(),Counter(),lambda x:0)["key"] for _ in range(4)]
        self.assertEqual(set(picks),{"a","b"})
