"""Two-link Wi-Fi 7 MLO simulator and baseline schedulers.

Each link is modelled as a single server with 802.11-style random backoff,
fixed PHY overhead and up to MAXIMUM_RETRIES retransmissions. The foreground
flow and the background traffic on each link share that link's queue.
"""

import heapq
import random

PACKET_BITS = 1500 * 8
LINK_RATE_BITS_PER_SECOND = 200e6
PHY_OVERHEAD_SECONDS = 100e-6
SLOT_TIME_SECONDS = 9e-6
MAXIMUM_RETRIES = 7
INITIAL_CONTENTION_WINDOW = 15
MAXIMUM_CONTENTION_WINDOW = 1023


class WirelessLink:
    """One wireless link with time-varying background load and loss."""

    def __init__(self, condition_segments, random_generator):
        # Each segment is (start, end, background_rate, loss_probability).
        self.condition_segments = condition_segments
        self.random_generator = random_generator
        self.busy_until = 0.0  # time when the last queued transmission finishes

    def loss_probability_at(self, time_now):
        for start, end, background_rate, loss_probability in self.condition_segments:
            if start <= time_now < end:
                return loss_probability
        return 0.0

    def transmit(self, arrival_time):
        """Queue one packet and return (finish_time, retries, delivered)."""
        start_time = max(arrival_time, self.busy_until)
        loss_probability = self.loss_probability_at(start_time)
        contention_window = INITIAL_CONTENTION_WINDOW
        busy_time = 0.0
        retries = 0
        delivered = False
        # First attempt plus up to MAXIMUM_RETRIES retries.
        for attempt in range(MAXIMUM_RETRIES + 1):
            # Random backoff, then PHY overhead and serialisation time.
            backoff = self.random_generator.uniform(0, contention_window) * SLOT_TIME_SECONDS
            busy_time += backoff + PHY_OVERHEAD_SECONDS + PACKET_BITS / LINK_RATE_BITS_PER_SECOND
            if self.random_generator.random() >= loss_probability:
                delivered = True
                break
            retries += 1
            # Exponential backoff, capped at MAXIMUM_CONTENTION_WINDOW.
            contention_window = min(2 * contention_window + 1, MAXIMUM_CONTENTION_WINDOW)
        finish_time = start_time + busy_time
        self.busy_until = finish_time
        return finish_time, retries, delivered


class RoundRobinScheduler:
    """Send packets to links in a fixed rotation."""

    name = "Round-robin"

    def __init__(self, link_count, random_generator):
        self.link_count = link_count
        self.next_link = 0

    def choose_link(self, time_now, links):
        chosen_link = self.next_link
        self.next_link = (self.next_link + 1) % self.link_count
        return chosen_link

    def observe(self, link_index, delay, retries):
        pass


class StaticSplitScheduler:
    """Pick a link uniformly at random for every packet."""

    name = "Static split"

    def __init__(self, link_count, random_generator):
        self.link_count = link_count
        self.random_generator = random_generator

    def choose_link(self, time_now, links):
        return self.random_generator.randrange(self.link_count)

    def observe(self, link_index, delay, retries):
        pass


class EarliestAvailableScheduler:
    """Pick the link that will be free first.

    This is an oracle baseline: busy_until already includes background traffic
    and retries that have not happened yet, which a real device cannot know.
    """

    name = "Oracle earliest-available"

    def __init__(self, link_count, random_generator):
        self.random_generator = random_generator

    def choose_link(self, time_now, links):
        available_times = [max(link.busy_until, time_now) for link in links]
        earliest_time = min(available_times)
        candidates = [index for index, value in enumerate(available_times) if value == earliest_time]
        return self.random_generator.choice(candidates)

    def observe(self, link_index, delay, retries):
        pass


class MloAdaptScheduler:
    """MLO-Adapt v1: score links by smoothed delay and retry count.

    Uses a 20% switch margin and a 50 ms minimum dwell time so that the flow
    does not move between links too often. This is the version described in
    the proposal; v2 and v3 in new_schedulers.py use a queue-aware score.
    """

    name = "MLO-Adapt"

    def __init__(self, link_count, random_generator, delay_weight=1.0, retry_weight=2.0,
                 smoothing=0.2, switch_margin=0.2, minimum_dwell_seconds=0.05):
        self.average_delay_ms = [0.0] * link_count
        self.average_retries = [0.0] * link_count
        self.delay_weight = delay_weight
        self.retry_weight = retry_weight
        self.smoothing = smoothing
        self.switch_margin = switch_margin
        self.minimum_dwell_seconds = minimum_dwell_seconds
        self.current_link = 0
        self.last_switch_time = 0.0

    def score(self, link_index):
        return (self.delay_weight * self.average_delay_ms[link_index]
                + self.retry_weight * self.average_retries[link_index])

    def observe(self, link_index, delay, retries):
        # Exponential moving averages from completed packets only.
        a = self.smoothing
        self.average_delay_ms[link_index] = (1 - a) * self.average_delay_ms[link_index] + a * delay * 1000
        self.average_retries[link_index] = (1 - a) * self.average_retries[link_index] + a * retries

    def choose_link(self, time_now, links):
        scores = [self.score(index) for index in range(len(links))]
        best_link = scores.index(min(scores))
        dwell_finished = time_now - self.last_switch_time >= self.minimum_dwell_seconds
        clearly_better = scores[self.current_link] > scores[best_link] * (1 + self.switch_margin)
        if best_link != self.current_link and dwell_finished and clearly_better:
            self.current_link = best_link
            self.last_switch_time = time_now
        return self.current_link


def poisson_arrivals(rate, start, end, random_generator):
    """Return sorted Poisson arrival times in [start, end)."""
    arrival_times = []
    if rate <= 0:
        return arrival_times
    current_time = start
    while True:
        current_time += random_generator.expovariate(rate)
        if current_time >= end:
            return arrival_times
        arrival_times.append(current_time)


def run_simulation(scenario, scheduler_class, seed, duration, foreground_rate):
    """Run one simulation seed and return delay, retry and switch statistics."""
    traffic_generator = random.Random(seed)
    # Each link gets its own RNG so that its background traffic and retries are
    # independent of the other link, while the foreground arrivals are shared.
    links = [WirelessLink(segments, random.Random(seed * 100 + index + 1))
             for index, segments in enumerate(scenario)]
    scheduler = scheduler_class(len(links), random.Random(seed + 5000))

    events = [(t, True, -1) for t in poisson_arrivals(foreground_rate, 0, duration, traffic_generator)]
    for link_index, segments in enumerate(scenario):
        for start, end, background_rate, loss in segments:
            events += [(t, False, link_index) for t in poisson_arrivals(background_rate, start, end, traffic_generator)]
    events.sort()

    # Feedback is delivered only when the packet's transmission has finished,
    # so the scheduler cannot see a packet's delay or retries before then.
    pending_feedback = []
    arrival_times, delays_ms, chosen_links = [], [], []
    sent_count = 0
    total_retries = 0
    for time_now, is_foreground, background_link in events:
        while pending_feedback and pending_feedback[0][0] <= time_now:
            _, link_index, delay, retries = heapq.heappop(pending_feedback)
            scheduler.observe(link_index, delay, retries)
        if not is_foreground:
            links[background_link].transmit(time_now)
            continue
        chosen = scheduler.choose_link(time_now, links)
        finish_time, retries, delivered = links[chosen].transmit(time_now)
        heapq.heappush(pending_feedback, (finish_time, chosen, finish_time - time_now, retries))
        sent_count += 1
        total_retries += retries
        chosen_links.append(chosen)
        if delivered:
            arrival_times.append(time_now)
            delays_ms.append((finish_time - time_now) * 1000)

    switches = sum(1 for a, b in zip(chosen_links, chosen_links[1:]) if a != b)
    return {"arrival_times": arrival_times, "delays_ms": delays_ms, "sent": sent_count,
            "delivered": len(delays_ms), "switches": switches, "duration": duration,
            "retries": total_retries}
