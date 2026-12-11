# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/openedx/platform-plugin-aspects/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                                               |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|----------------------------------------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/platform\_plugin\_aspects/\_\_init\_\_.py                                      |        5 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/apps.py                                              |        9 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/extensions/\_\_init\_\_.py                           |        0 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/extensions/filters.py                                |       37 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/management/\_\_init\_\_.py                           |        0 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/management/commands/\_\_init\_\_.py                  |        0 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/management/commands/dump\_data\_to\_clickhouse.py    |       67 |        0 |       18 |        0 |    100% |           |
| src/platform\_plugin\_aspects/management/commands/load\_test\_tracking\_events.py  |      111 |        0 |        6 |        0 |    100% |           |
| src/platform\_plugin\_aspects/management/commands/monitor\_load\_test\_tracking.py |      157 |        5 |       16 |        2 |     95% |158-\>162, 176-184 |
| src/platform\_plugin\_aspects/signals.py                                           |       75 |        8 |        4 |        0 |     90% |94-110, 208, 246, 293 |
| src/platform\_plugin\_aspects/sinks/\_\_init\_\_.py                                |       11 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/base\_sink.py                                  |      166 |        2 |       38 |        1 |     99% |   386-389 |
| src/platform\_plugin\_aspects/sinks/catalog\_pathway\_sink.py                      |       29 |        0 |        2 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/competency\_criterion\_sink.py                 |       34 |        1 |        2 |        0 |     97% |        56 |
| src/platform\_plugin\_aspects/sinks/course\_enrollment\_sink.py                    |       34 |        0 |        6 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/course\_overview\_sink.py                      |      104 |        0 |       24 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/external\_id\_sink.py                          |       11 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/pathway\_enrollment\_sink.py                   |       11 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/serializers.py                                 |      184 |        9 |       14 |        2 |     93% |35, 37-40, 223, 402, 427, 535, 616 |
| src/platform\_plugin\_aspects/sinks/student\_competency\_status\_sink.py           |       27 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/tag\_sink.py                                   |       30 |        0 |        2 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/user\_profile\_sink.py                         |       11 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/sinks/user\_retire\_sink.py                          |       22 |        0 |        4 |        0 |    100% |           |
| src/platform\_plugin\_aspects/tasks.py                                             |       29 |        0 |        4 |        0 |    100% |           |
| src/platform\_plugin\_aspects/urls.py                                              |        6 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/utils.py                                             |      155 |        0 |       36 |        0 |    100% |           |
| src/platform\_plugin\_aspects/views.py                                             |      119 |        0 |       18 |        2 |     99% |122-\>125, 221-\>226 |
| src/platform\_plugin\_aspects/waffle.py                                            |        1 |        0 |        0 |        0 |    100% |           |
| src/platform\_plugin\_aspects/xblock.py                                            |       79 |        2 |       14 |        2 |     96% |  161, 211 |
| **TOTAL**                                                                          | **1524** |   **27** |  **208** |    **9** | **98%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/openedx/platform-plugin-aspects/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/openedx/platform-plugin-aspects/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/openedx/platform-plugin-aspects/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/openedx/platform-plugin-aspects/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fopenedx%2Fplatform-plugin-aspects%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/openedx/platform-plugin-aspects/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.