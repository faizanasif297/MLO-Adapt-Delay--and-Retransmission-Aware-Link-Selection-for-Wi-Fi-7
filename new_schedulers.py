"""Queue-aware link selection schedulers (shortest own queue, MLO-Adapt v2/v3)."""

from collections import deque


class OwnQueueScheduler:
    """Send each packet to the link with the fewest own outstanding packets.

    This is the realistic baseline: it only uses information a real device has,
    namely how many of its own packets are still waiting on each link.
    """

    name = "Shortest own queue"

    def __init__(self, link_count, random_generator):
        self.random_generator = random_generator
        self.outstanding = [0] * link_count

    def choose_link(self, time_now, links):
        shortest = min(self.outstanding)
        chosen = self.random_generator.choice(
            [i for i, n in enumerate(self.outstanding) if n == shortest])
        self.outstanding[chosen] += 1
        return chosen

    def observe(self, link_index, delay, retries):
        self.outstanding[link_index] -= 1


class MloAdaptV2Scheduler:
    """MLO-Adapt v2: queue-aware score plus probing of stale links.

    For each link i the score is:
        (packets waiting on link i + 1) * measured time per packet
        * (1 + retry_weight * average retries)

    A link that has not been used for probe_interval seconds is tried once so
    that its delay estimate does not go stale. Near-equal links (within
    tie_margin) are split randomly instead of always picking the first one.
    """

    name = "MLO-Adapt v2"

    def __init__(self, link_count, random_generator, retry_weight=0.5, smoothing=0.1,
                 probe_interval=0.02, tie_margin=0.05):
        self.random_generator = random_generator
        self.retry_weight = retry_weight
        self.smoothing = smoothing
        self.probe_interval = probe_interval
        self.tie_margin = tie_margin
        self.packet_time_ms = [0.2] * link_count
        self.average_retries = [0.0] * link_count
        self.last_used = [0.0] * link_count
        # positions[i] holds the queue position (1 = next to finish) of each
        # packet we have sent to link i but whose feedback has not arrived yet.
        self.positions = [deque() for _ in range(link_count)]

    def score(self, i):
        waiting = len(self.positions[i]) + 1
        return waiting * self.packet_time_ms[i] * (1 + self.retry_weight * self.average_retries[i])

    def choose_link(self, time_now, links):
        # Probe an idle link if its estimate has not been refreshed recently.
        stale = [i for i in range(len(links))
                 if not self.positions[i] and time_now - self.last_used[i] > self.probe_interval]
        if stale:
            chosen = stale[0]
        else:
            scores = [self.score(i) for i in range(len(links))]
            limit = min(scores) * (1 + self.tie_margin)
            chosen = self.random_generator.choice([i for i, s in enumerate(scores) if s <= limit])
        self.positions[chosen].append(len(self.positions[chosen]) + 1)
        self.last_used[chosen] = time_now
        return chosen

    def observe(self, link_index, delay, retries):
        a = self.smoothing
        position = self.positions[link_index].popleft()
        # Divide by the queue position to estimate the time for one packet.
        self.packet_time_ms[link_index] = ((1 - a) * self.packet_time_ms[link_index]
                                           + a * delay * 1000 / position)
        self.average_retries[link_index] = (1 - a) * self.average_retries[link_index] + a * retries


class MloAdaptV3Scheduler:
    """v2 without the probing step. Tests showed probing slightly hurt tail delay.

    A link that looks bad stops being used, so its own queue stays empty while the
    good link's queue grows. The growing queue raises the good link's score until the
    other link looks worth trying again, so no separate probing is needed.
    """

    name = "MLO-Adapt v3"

    def __init__(self, link_count, random_generator, retry_weight=0.5, smoothing=0.1,
                 tie_margin=0.05):
        self.random_generator = random_generator
        self.retry_weight = retry_weight
        self.smoothing = smoothing
        self.tie_margin = tie_margin
        self.packet_time_ms = [0.2] * link_count
        self.average_retries = [0.0] * link_count
        self.positions = [deque() for _ in range(link_count)]

    def score(self, i):
        waiting = len(self.positions[i]) + 1
        return waiting * self.packet_time_ms[i] * (1 + self.retry_weight * self.average_retries[i])

    def choose_link(self, time_now, links):
        scores = [self.score(i) for i in range(len(links))]
        limit = min(scores) * (1 + self.tie_margin)
        chosen = self.random_generator.choice([i for i, s in enumerate(scores) if s <= limit])
        self.positions[chosen].append(len(self.positions[chosen]) + 1)
        return chosen

    def observe(self, link_index, delay, retries):
        a = self.smoothing
        position = self.positions[link_index].popleft()
        self.packet_time_ms[link_index] = ((1 - a) * self.packet_time_ms[link_index]
                                           + a * delay * 1000 / position)
        self.average_retries[link_index] = (1 - a) * self.average_retries[link_index] + a * retries
