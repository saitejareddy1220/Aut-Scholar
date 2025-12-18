"""Enable running eval as module: python -m packages.core.eval.rank_eval"""

import asyncio

from packages.core.eval.rank_eval import main

if __name__ == "__main__":
    asyncio.run(main())
