import unittest
from tests.cases import run_case,NAMES
class PrototypeTests(unittest.TestCase):pass

def make_test(index):
    def test(self):
        row=run_case(index)
        self.assertTrue(row['ok'],str(row))
    return test

for index,name in enumerate(NAMES,1):setattr(PrototypeTests,f'test_{index:02d}',make_test(index))
if __name__=='__main__':unittest.main()
