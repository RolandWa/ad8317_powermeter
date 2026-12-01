#include <stdint.h>
#include "fw_version.h"

const char g_fwVersion[] = FW_VERSION_STRING " " FW_BUILD_ID;

static volatile uint32_t s_counter;
static volatile float s_fpuProbe = 1.5f;

int main(void)
{
	for (;;) {
		s_counter++;
		s_fpuProbe = s_fpuProbe * 1.0001f;
	}
}
