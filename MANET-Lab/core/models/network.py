from enum import Enum
from pydantic import BaseModel, Field, model_validator


class WifiStandard(str, Enum):
    WIFI_80211A = "802.11a"
    WIFI_80211B = "802.11b"
    WIFI_80211G = "802.11g"
    WIFI_80211N = "802.11n"
    WIFI_80211AC = "802.11ac"
    WIFI_80211AX = "802.11ax"


class PropagationModel(str, Enum):
    FRIIS = "friis"
    LOG_DISTANCE = "log_distance"
    TWO_RAY_GROUND = "two_ray_ground"


class FadingModel(str, Enum):
    NONE = "none"
    NAKAGAMI = "nakagami"


class NetworkConfig(BaseModel):

    wifi_standard: WifiStandard = (
        WifiStandard.WIFI_80211G
    )

    frequency_ghz: float = Field(
        default=2.4,
        gt=0
    )

    channel_width_mhz: int = Field(
        default=20,
        gt=0
    )

    tx_power_dbm: float = 20.0
    tx_power_control_enabled: bool = False
    # Opt-in: pre-populated ARP caches (removes synchronized ARP-retry stalls).
    static_arp: bool = False
    min_tx_power_dbm: float = Field(default=0, ge=-30, le=30, allow_inf_nan=False)
    max_tx_power_dbm: float = Field(default=25, ge=-30, le=30, allow_inf_nan=False)
    energy_initial_j: float | None = Field(default=None, ge=0.1, allow_inf_nan=False)

    noise_figure_db: float = Field(
        default=7.0,
        ge=0
    )

    propagation_model: PropagationModel = (
        PropagationModel.LOG_DISTANCE
    )

    fading_model: FadingModel = (
        FadingModel.NONE
    )

    path_loss_exponent: float = Field(
        default=3.0,
        gt=0
    )

    max_queue_packets: int = Field(
        default=100,
        gt=0
    )

    # MAC attempts per unicast frame before a link break is reported (dot11ShortRetryLimit); 0 keeps the ns-3 default of 7
    mac_retry: int = Field(
        default=0,
        ge=0,
        le=16
    )

    @model_validator(mode="after")
    def validate_power_limits(self):
        if self.min_tx_power_dbm > self.max_tx_power_dbm:
            raise ValueError("Minimum TX power cannot exceed maximum TX power")
        if (self.energy_initial_j is not None and not self.tx_power_control_enabled
                and not -30 <= self.tx_power_dbm <= 30):
            raise ValueError("Radio energy requires fixed TX power between -30 and 30 dBm")
        return self
