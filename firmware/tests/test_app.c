#include "unity.h"
#include "app.h"
#include "fake_hal_tick.h"

void setUp(void)
{
	fakeTickSet(0U);
	appInit();
}

void tearDown(void)
{
}

// One main-loop pass, as main.c will call it
static void pollOnce(void)
{
	appPoll(HAL_GetTick());
}

void testInitClearsTickCount(void)
{
	fakeTickSet(500U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
	appInit();
	TEST_ASSERT_EQUAL_UINT32(0U, appGetTickCount());
}

void testNoTickBeforeTenMs(void)
{
	for (uint32_t t = 0U; t < 10U; t++) {
		fakeTickSet(t);
		pollOnce();
	}
	TEST_ASSERT_EQUAL_UINT32(0U, appGetTickCount());
}

void testTickAtExactlyTenMs(void)
{
	fakeTickSet(9U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(0U, appGetTickCount());
	fakeTickSet(10U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
}

void testRepeatedPollInsideWindowCountsOnce(void)
{
	fakeTickSet(10U);
	for (int i = 0; i < 5; i++) {
		pollOnce();
	}
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
}

void testPeriodIsMeasuredFromLastAcceptedTick(void)
{
	fakeTickSet(10U);
	pollOnce();
	fakeTickSet(19U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
	fakeTickSet(20U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(2U, appGetTickCount());
}

void testLateCallCountsOnlyOnce(void)
{
	fakeTickSet(1000U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
}

void testOneKilohertzLoopGivesOneHundredTicksPerSecond(void)
{
	for (uint32_t t = 1U; t <= 1000U; t++) {
		fakeTickSet(t);
		pollOnce();
	}
	TEST_ASSERT_EQUAL_UINT32(100U, appGetTickCount());
}

void testTickCounterWrapAcrossTenMsWindow(void)
{
	fakeTickSet(0xFFFFFFF0U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
	// 15 ms later, still before the wrap
	fakeTickSet(0xFFFFFFFFU);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(2U, appGetTickCount());
	// 9 ms after the last accepted tick, counter has wrapped to 8
	fakeTickSet(0x00000008U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(2U, appGetTickCount());
	// exactly 10 ms after the last accepted tick
	fakeTickSet(0x00000009U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(3U, appGetTickCount());
}

void testFakeAdvanceWrapsLikeSysTick(void)
{
	fakeTickSet(0xFFFFFFFBU);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
	fakeTickAdvance(9U);
	TEST_ASSERT_EQUAL_UINT32(4U, HAL_GetTick());
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(1U, appGetTickCount());
	fakeTickAdvance(1U);
	pollOnce();
	TEST_ASSERT_EQUAL_UINT32(2U, appGetTickCount());
}

int main(void)
{
	UNITY_BEGIN();
	RUN_TEST(testInitClearsTickCount);
	RUN_TEST(testNoTickBeforeTenMs);
	RUN_TEST(testTickAtExactlyTenMs);
	RUN_TEST(testRepeatedPollInsideWindowCountsOnce);
	RUN_TEST(testPeriodIsMeasuredFromLastAcceptedTick);
	RUN_TEST(testLateCallCountsOnlyOnce);
	RUN_TEST(testOneKilohertzLoopGivesOneHundredTicksPerSecond);
	RUN_TEST(testTickCounterWrapAcrossTenMsWindow);
	RUN_TEST(testFakeAdvanceWrapsLikeSysTick);
	return UNITY_END();
}
