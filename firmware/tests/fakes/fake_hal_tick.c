#include "fake_hal_tick.h"

static uint32_t s_fakeTickMs;

uint32_t HAL_GetTick(void)
{
	return s_fakeTickMs;
}

void fakeTickSet(uint32_t tickMs)
{
	s_fakeTickMs = tickMs;
}

// Unsigned addition wraps at 2^32 like the 1 ms SysTick counter
void fakeTickAdvance(uint32_t deltaMs)
{
	s_fakeTickMs += deltaMs;
}
