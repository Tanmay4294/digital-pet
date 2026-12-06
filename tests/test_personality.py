from app.personality import PetStats, level_for_xp


def test_pet_stats_clamp_and_decay():
    stats = PetStats(mood=120, hunger=-5, energy=50, xp=-10)
    assert (stats.mood, stats.hunger, stats.energy, stats.xp) == (100, 0, 50, 0)
    stats.elapse_minutes(60)
    assert stats.hunger == 9
    assert stats.energy == 47
    assert stats.mood == 98.2


def test_feed_play_and_level_progression():
    stats = PetStats(mood=90, hunger=10, energy=5)
    stats.feed()
    assert (stats.hunger, stats.mood) == (0, 95)
    stats.play()
    assert (stats.mood, stats.energy) == (100, 0)
    assert level_for_xp(0) == 1
    assert level_for_xp(100) == 2
    assert level_for_xp(400) == 3
