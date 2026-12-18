import configparser
import os


def load_config(paths, env=None, prefix="APP_"):
    parser = configparser.ConfigParser()
    parser.read(paths[0])
    return {s: dict(parser[s]) for s in parser.sections()}
