from urllib import robotparser
from urllib.parse import urljoin
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class RobotsService:
    def __init__(self, user_agent: str, timeout: int) -> None:
        self.user_agent, self.timeout = user_agent, timeout

    def load(self, base_url: str) -> robotparser.RobotFileParser:
        robots_url = urljoin(base_url, "/robots.txt")
        parser = robotparser.RobotFileParser(robots_url)
        try:
            request = Request(robots_url, headers={"User-Agent": self.user_agent})
            with urlopen(request, timeout=self.timeout) as response:
                parser.parse(response.read().decode("utf-8", errors="replace").splitlines())
        except (HTTPError, URLError, TimeoutError):
            parser.parse([])
        return parser

    @staticmethod
    def allowed(parser: robotparser.RobotFileParser, url: str, user_agent: str) -> bool:
        return parser.can_fetch(user_agent, url)
