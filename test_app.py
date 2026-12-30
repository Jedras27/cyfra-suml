import unittest

import numpy as np
from streamlit.testing.v1 import AppTest

from model import recognize, train


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = train()

    def test_split(self):
        data = self.run_data
        self.assertEqual(data.x_train.shape, (1437, 64))
        self.assertEqual(data.x_test.shape, (360, 64))
        self.assertEqual(set(data.y_test), set(range(10)))

    def test_quality(self):
        data = self.run_data
        self.assertGreaterEqual(np.mean(data.predictions == data.y_test), 0.95)

    def test_neighbors_vote(self):
        data = self.run_data
        for row, expected in zip(data.x_test, data.predictions):
            answer, indices = recognize(data, row)
            votes = np.bincount(data.y_train[indices])
            self.assertEqual(len(indices), 3)
            self.assertEqual(answer, votes.argmax())
            self.assertEqual(answer, expected)

    def test_bad_image(self):
        for row in ([], [0]*64, [17]*64, [-1]*64, [np.nan]*64):
            with self.assertRaises(ValueError):
                recognize(self.run_data, row)


class InterfaceTests(unittest.TestCase):
    def test_examples(self):
        app = AppTest.from_file("app.py", default_timeout=15).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "5")
        app.number_input[0].set_value(52).run()
        self.assertTrue(app.warning)
        app.radio[0].set_value("Pomyłki modelu").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "1")
        self.assertTrue(app.warning)

    def test_empty_canvas(self):
        app = AppTest.from_file("app.py", default_timeout=15).run()
        app.radio[0].set_value("Rysunek").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.info)
