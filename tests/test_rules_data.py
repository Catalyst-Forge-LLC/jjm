from datetime import date

from trials.rules_data import first, partition


def test_whole_groups_and_unused_years():
    def row(i, year):
        return i, date(year, 1, 1), str(i), "crime"

    train, groups = partition([[row(1, 2008)], [row(2, 2008), row(3, 2009)],
                               [row(4, 2010)], [row(5, 2012)], [row(6, 2013), row(7, 2015)],
                               [row(8, 2015), row(9, 2018)], [row(10, 2016)], [row(11, 2021)]])
    assert train == [row(1, 2008)]
    assert groups == {"discovery": [row(4, 2010)], "validation": [row(5, 2012)], "test": [row(9, 2018)]}


def test_first_eligible_body_line():
    prose = "An incident near the bridge attracted the attention of several people this morning."
    assert first("Sports\n" + prose + "\n" + prose.upper()) == prose
    assert first("") == ""
