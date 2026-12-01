#include "app.h"
#include "fw_version.h"

#define APP_TICK_PERIOD_MS 10U

static uint32_t s_lastTickMs;
static uint32_t s_tickCount;

void appInit(void)
{
	s_lastTickMs = 0U;
	s_tickCount = 0U;
}

// Non-blocking task gate; call from the main loop with HAL_GetTick()
void appPoll(uint32_t nowMs)
{
	if ((uint32_t)(nowMs - s_lastTickMs) < APP_TICK_PERIOD_MS) {
		return;
	}
	s_lastTickMs = nowMs;
	s_tickCount++;
}

// Number of accepted 10 ms ticks since appInit()
uint32_t appGetTickCount(void)
{
	return s_tickCount;
}
